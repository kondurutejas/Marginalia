#!/usr/bin/env python3
"""
Marginalia RAG Evaluation Script

Creates a sample PDF from the textbook text, ingests it, then runs
each question through the retrieval pipeline and scores:
  1. Retrieval Hit Rate — did the retriever find a relevant passage?
  2. Answer Accuracy   — does the generated answer contain the expected key phrases?

Usage:
  cd backend
  python -m eval.run_eval          (after pip install -r requirements.txt)

Environment:
  Requires a configured LLM_API_KEY for the generation step.
  Set SKIP_LLM=1 to evaluate retrieval only (no generation).

Output:
  Prints per-question results and aggregate scores.
"""

import asyncio
import json
import os
import sys
import tempfile
from pathlib import Path

# ── Setup paths ────────────────────────────────
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

os.environ.setdefault("SECRET_KEY", "eval-secret")
os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///./eval_data/eval.db")
os.environ.setdefault("CHROMA_PERSIST_DIR", "./eval_data/chroma")
os.environ.setdefault("UPLOAD_DIR", "./eval_data/uploads")
os.environ.setdefault("EMBEDDING_PROVIDER", "local")
os.environ.setdefault("EMBEDDING_MODEL", "all-MiniLM-L6-v2")

SKIP_LLM = os.environ.get("SKIP_LLM", "1") == "1"

from app.services.pdf_parser import parse_pdf
from app.services.chunker import chunk_document
from app.services.embeddings import get_embedding_provider
from app.services.vector_store import store_chunks, get_chroma_client
from app.services.retriever import hybrid_retrieve


def create_eval_pdf(text_path: Path, output_path: Path) -> None:
    """Convert the plain text sample document into a multi-page PDF."""
    import fitz

    text = text_path.read_text(encoding="utf-8")
    doc = fitz.open()

    # Split into pages of ~3000 chars each
    page_size = 3000
    for i in range(0, len(text), page_size):
        page_text = text[i : i + page_size]
        page = doc.new_page()
        # Insert text with wrapping
        rect = fitz.Rect(50, 50, 545, 792)
        page.insert_textbox(rect, page_text, fontsize=10, fontname="helv")

    doc.save(str(output_path))
    doc.close()
    print(f"Created eval PDF: {output_path} ({doc.page_count if hasattr(doc, 'page_count') else '?'} pages)")


async def run_evaluation():
    # ── Load eval set ──────────────────────────
    eval_path = ROOT / "eval" / "eval_set.json"
    with open(eval_path) as f:
        eval_data = json.load(f)

    pairs = eval_data["pairs"]
    print(f"Loaded {len(pairs)} evaluation pairs\n")

    # ── Create sample PDF ──────────────────────
    text_path = ROOT / "eval" / "sample_documents" / "ir_textbook.txt"
    eval_dir = Path("./eval_data")
    eval_dir.mkdir(parents=True, exist_ok=True)
    (eval_dir / "uploads").mkdir(exist_ok=True)

    pdf_path = eval_dir / "uploads" / "ir_textbook_sample.pdf"
    create_eval_pdf(text_path, pdf_path)

    # ── Ingest ─────────────────────────────────
    print("Parsing and chunking...")
    parsed = parse_pdf(pdf_path)
    print(f"  Pages: {parsed.total_pages}, Text pages: {len(parsed.text_pages)}")

    doc_id = "eval_doc_001"
    user_id = "eval_user"
    chunks = chunk_document(parsed, document_id=doc_id)
    print(f"  Chunks: {len(chunks)}")

    print("Embedding chunks (this may take a moment on first run)...")
    provider = get_embedding_provider()
    texts = [c.text for c in chunks]
    embeddings = provider.embed(texts)

    print("Storing in vector DB...")
    # Clear any existing eval collection
    client = get_chroma_client()
    try:
        client.delete_collection(f"user_{user_id}")
    except Exception:
        pass

    store_chunks(user_id=user_id, chunks=chunks, embeddings=embeddings)
    print("Ingestion complete.\n")

    # ── Evaluate retrieval ─────────────────────
    print("=" * 60)
    print("RETRIEVAL EVALUATION")
    print("=" * 60)

    retrieval_hits = 0
    retrieval_total = 0

    for pair in pairs:
        qid = pair["id"]
        question = pair["question"]
        expected = pair["expected_answer"]
        is_out_of_scope = expected == "NOT_IN_DOCUMENT"

        retrieved = await hybrid_retrieve(
            user_id=user_id,
            query=question,
            n_results=5,
            document_ids=[doc_id],
        )

        if is_out_of_scope:
            # For out-of-scope questions, we check if retrieved chunks
            # do NOT contain relevant information (they shouldn't match well)
            # We consider it a "hit" if the retriever returns low-relevance results
            # This is informational; the real test is the LLM refusing.
            print(f"  Q{qid}: [OUT OF SCOPE] Retrieved {len(retrieved)} chunks (expected: not relevant)")
            continue

        retrieval_total += 1

        # Check if any retrieved chunk contains key terms from the expected answer
        expected_lower = expected.lower()
        key_terms = [t.strip() for t in expected_lower.split() if len(t.strip()) > 4][:5]

        hit = False
        for chunk in retrieved:
            chunk_lower = chunk.text.lower()
            matches = sum(1 for term in key_terms if term in chunk_lower)
            if matches >= min(2, len(key_terms)):
                hit = True
                break

        if hit:
            retrieval_hits += 1
            print(f"  Q{qid}: HIT  - {question[:60]}...")
        else:
            print(f"  Q{qid}: MISS - {question[:60]}...")

    hit_rate = (retrieval_hits / retrieval_total * 100) if retrieval_total > 0 else 0
    print(f"\nRetrieval Hit Rate: {retrieval_hits}/{retrieval_total} = {hit_rate:.1f}%")

    # ── Evaluate generation (if LLM configured) ─
    if SKIP_LLM:
        print("\n[SKIP_LLM=1] Skipping LLM generation evaluation.")
        print("Set SKIP_LLM=0 and configure LLM_API_KEY to run full evaluation.\n")
    else:
        print("\n" + "=" * 60)
        print("GENERATION EVALUATION")
        print("=" * 60)

        from app.services.rag import query_documents

        generation_correct = 0
        generation_total = 0

        for pair in pairs:
            qid = pair["id"]
            question = pair["question"]
            expected = pair["expected_answer"]
            is_out_of_scope = expected == "NOT_IN_DOCUMENT"

            answer_parts = []
            async for chunk in query_documents(
                user_id=user_id,
                question=question,
                document_ids=[doc_id],
            ):
                if not chunk.startswith("CITATIONS:"):
                    answer_parts.append(chunk)

            answer = "".join(answer_parts).strip()

            if is_out_of_scope:
                # The model should refuse / say it can't find the answer
                refusal_phrases = ["could not find", "not contain", "no relevant", "not in", "unable to find"]
                refused = any(p in answer.lower() for p in refusal_phrases)
                if refused:
                    generation_correct += 1
                    print(f"  Q{qid}: CORRECT REFUSAL")
                else:
                    print(f"  Q{qid}: INCORRECT (should have refused)")
                generation_total += 1
                continue

            generation_total += 1

            # Check if key concepts from expected answer appear in generated answer
            expected_lower = expected.lower()
            answer_lower = answer.lower()
            key_phrases = [p.strip() for p in expected_lower.split(",") if len(p.strip()) > 3]
            if not key_phrases:
                key_phrases = [expected_lower[:50]]

            matches = sum(1 for p in key_phrases if p in answer_lower)
            correct = matches >= max(1, len(key_phrases) // 2)

            if correct:
                generation_correct += 1
                print(f"  Q{qid}: CORRECT")
            else:
                print(f"  Q{qid}: INCORRECT")
                print(f"         Expected key phrases: {key_phrases[:3]}")
                print(f"         Got: {answer[:100]}...")

        accuracy = (generation_correct / generation_total * 100) if generation_total > 0 else 0
        print(f"\nAnswer Accuracy: {generation_correct}/{generation_total} = {accuracy:.1f}%")

    # ── Summary ────────────────────────────────
    print("\n" + "=" * 60)
    print("SUMMARY")
    print("=" * 60)
    print(f"  Retrieval Hit Rate: {hit_rate:.1f}%")
    if not SKIP_LLM:
        print(f"  Answer Accuracy:    {accuracy:.1f}%")
    print(f"  Chunks indexed:     {len(chunks)}")
    print(f"  Pages parsed:       {parsed.total_pages}")


if __name__ == "__main__":
    asyncio.run(run_evaluation())
