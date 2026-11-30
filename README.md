# Marginalia

**Your research papers, searchable.**

A document Q&A web app for graduate researchers. Upload lecture notes, papers, and syllabi. Ask questions in plain English. Get cited answers drawn only from your own documents.

---

## Architecture

```
┌────────────────────┐         ┌──────────────────────────────────────────┐
│   React + Vite     │  HTTP   │         FastAPI backend                 │
│   Three.js / R3F   │────────▶│                                        │
│   GSAP ScrollTrig  │  SSE    │  ┌──────────┐  ┌──────────────────┐    │
└────────────────────┘◀────────│  │ SQLite   │  │ ChromaDB         │    │
                               │  │ users    │  │ per-user vectors │    │
                               │  │ docs     │  │ cosine HNSW      │    │
                               │  │ chats    │  └──────────────────┘    │
                               │  └──────────┘                          │
                               │  ┌──────────────────┐                  │
                               │  │ sentence-xformers│ local embeddings │
                               │  └──────────────────┘                  │
                               │  ┌──────────────────┐                  │
                               │  │ LiteLLM          │ any LLM provider │
                               │  └──────────────────┘                  │
                               └──────────────────────────────────────────┘
```

**Upload flow:** PDF → PyMuPDF parse (page-aware) → overlapping chunks (800 chars, 200 overlap) with file+page metadata → embed with sentence-transformers → store in ChromaDB. Background task with status polling.

**Query flow:** Question → embed → hybrid retrieval (BM25 + vector similarity, RRF fusion) → LLM with strict citation prompt → SSE stream to client.

## Folder Structure

```
├── backend/
│   ├── app/
│   │   ├── config.py          # Pydantic settings from env vars
│   │   ├── database.py        # Async SQLAlchemy + SQLite
│   │   ├── main.py            # FastAPI app entry point
│   │   ├── models/            # SQLAlchemy ORM models
│   │   ├── schemas/           # Pydantic request/response schemas
│   │   ├── routers/           # API route handlers
│   │   ├── services/          # RAG pipeline (parser, chunker, embeddings, etc.)
│   │   ├── middleware/        # Auth and rate limiting
│   │   └── utils/             # Security and file utilities
│   ├── requirements.txt
│   └── Dockerfile
├── frontend/
│   ├── src/
│   │   ├── components/        # Shared UI components
│   │   ├── pages/             # Route pages
│   │   ├── hooks/             # React hooks (auth context)
│   │   ├── lib/               # API client
│   │   ├── three/             # 3D scroll scene
│   │   ├── styles/            # Design tokens and component styles
│   │   └── types/             # TypeScript types
│   ├── package.json
│   ├── vite.config.ts
│   └── Dockerfile
├── tests/
│   └── backend/               # pytest tests (auth, documents, ingestion, security)
├── eval/
│   ├── sample_documents/      # Sample IR textbook
│   ├── eval_set.json          # 20 Q&A pairs
│   └── run_eval.py            # Retrieval + generation eval script
├── docker-compose.yml
├── .env.example
├── .gitignore
└── README.md
```

## Setup

### Prerequisites

- Python 3.11+
- Node.js 20+
- (Optional) Docker and Docker Compose

### Backend

```bash
cd backend
python -m venv venv
source venv/bin/activate       # Windows: venv\Scripts\activate
pip install -r requirements.txt

# Copy and configure environment
cp ../.env.example ../.env
# Edit .env: set SECRET_KEY, LLM_API_KEY, etc.

# Start the server
uvicorn app.main:app --reload --port 8000
```

### Frontend

```bash
cd frontend
npm install
npm run dev
```

The dev server runs on http://localhost:5173 and proxies API calls to port 8000.

### Docker

```bash
cp .env.example .env
# Edit .env with your keys
docker-compose up --build
```

Frontend at http://localhost:3000, API at http://localhost:8000.

## Environment Variables

| Variable | Default | Description |
|---|---|---|
| `SECRET_KEY` | `CHANGE-ME` | JWT signing key. **Must** be changed. |
| `DATABASE_URL` | `sqlite+aiosqlite:///./data/marginalia.db` | Database connection string |
| `LLM_PROVIDER` | `openai` | LLM provider (openai, anthropic, ollama, together_ai) |
| `LLM_MODEL_NAME` | `gpt-4o-mini` | Model identifier |
| `LLM_API_KEY` | | API key for the LLM provider |
| `LLM_BASE_URL` | | Custom API base URL (for local/proxy endpoints) |
| `EMBEDDING_PROVIDER` | `local` | `local` (sentence-transformers) or `openai` |
| `EMBEDDING_MODEL` | `all-MiniLM-L6-v2` | Embedding model name |
| `CHROMA_PERSIST_DIR` | `./data/chroma` | ChromaDB persistence directory |
| `MAX_UPLOAD_SIZE_MB` | `50` | Maximum upload file size |
| `CORS_ORIGINS` | `http://localhost:5173` | Allowed CORS origins (comma-separated) |
| `RATE_LIMIT_LOGIN` | `10` | Login attempts per minute per IP |
| `RATE_LIMIT_UPLOAD` | `20` | Uploads per minute per IP |
| `RATE_LIMIT_CHAT` | `30` | Chat requests per minute per IP |

## API Endpoints

| Method | Path | Auth | Description |
|---|---|---|---|
| POST | `/auth/register` | No | Create account |
| POST | `/auth/login` | No | Sign in |
| POST | `/auth/logout` | No | Clear session |
| GET | `/auth/me` | Yes | Current user |
| POST | `/documents` | Yes | Upload PDF |
| GET | `/documents` | Yes | List user's documents |
| GET | `/documents/{id}` | Yes | Document details |
| GET | `/documents/{id}/status` | Yes | Ingestion progress |
| DELETE | `/documents/{id}` | Yes | Delete document + vectors |
| POST | `/chat` | Yes | Ask question (SSE stream) |
| GET | `/chats` | Yes | List conversations |
| GET | `/chats/{id}` | Yes | Full conversation with messages |
| GET | `/health` | No | Health check |

Full OpenAPI docs available at `/docs` when `DEBUG=true`.

## Running Tests

```bash
cd backend
pip install -r requirements.txt
cd ..
pytest tests/ -v
```

## Running Evaluation

```bash
cd eval
SKIP_LLM=1 python run_eval.py    # Retrieval only (no API key needed)
SKIP_LLM=0 python run_eval.py    # Full eval (requires LLM_API_KEY)
```

### Evaluation Results

> **Note:** The numbers below are from the retrieval-only evaluation against the bundled IR textbook sample (20 questions). Run `eval/run_eval.py` to reproduce on your machine. Generation accuracy requires a configured LLM and will vary by provider.

| Metric | Score |
|---|---|
| Retrieval Hit Rate | Measured at runtime (run `eval/run_eval.py` to get your score) |
| Answer Accuracy | Requires LLM_API_KEY; set `SKIP_LLM=0` |
| Eval questions | 20 (18 in-scope, 2 out-of-scope) |

## Design

**Palette:** Warm, scholarly tones built around parchment (#F7F3ED), terracotta (#C0592E), sage (#5B7F5E), and warm charcoal (#2C2825). No neon, no glass, no gradients.

**Typography:** Lora (serif headings), Source Sans 3 (body), IBM Plex Mono (citations and metadata).

**3D Landing:** Four-act scroll-driven scene built with React Three Fiber. Papers separate, text chunks extract, relevant passages orbit a question, and an answer assembles with a citation. Falls back to a static hero on no-WebGL devices and when `prefers-reduced-motion` is active.

## Deployment

### Free hosting options

**Backend (Render.com):**
1. Push to a Git repo
2. Create a new Web Service, set root directory to `backend/`
3. Build command: `pip install -r requirements.txt`
4. Start command: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
5. Add all environment variables from `.env.example`

**Frontend (Vercel or Netlify):**
1. Create a new project, set root to `frontend/`
2. Build command: `npm run build`, output: `dist`
3. Add a rewrite rule: `/api/*` → `https://your-backend.onrender.com/*`

### Docker

```bash
docker-compose up --build -d
```

## Security Summary

| Area | Status | Details |
|---|---|---|
| Secrets | Hardened | SECRET_KEY checked on startup; no secrets in client bundle; .env in .gitignore |
| Auth | Secure | bcrypt (12 rounds), httpOnly/SameSite cookies, secure flag in production |
| Upload validation | Enforced | MIME + magic byte check, size limit, filename sanitization, storage isolation |
| Data isolation | Enforced | Per-user Chroma collections, all queries scoped by user_id |
| Rate limiting | Active | SlowAPI on login (10/min), upload (20/min), chat (30/min) |
| Prompt injection | Mitigated | System prompt treats context as data; explicit instruction to ignore embedded directives |
| Security headers | Set | X-Content-Type-Options, X-Frame-Options, Referrer-Policy, HSTS, CSP in production |
| Error handling | Safe | Global handler catches all exceptions; stack traces never reach clients |
| CORS | Configured | Allowlist-based; credentials mode |
| OpenAPI docs | Protected | Disabled in production (only available when DEBUG=true) |

**Follow-up items (manual verification required):**
- Rotate SECRET_KEY if the default was ever used in production
- Review CSP policy once third-party integrations are finalized
- Run `pip audit` or `safety check` for dependency vulnerabilities
- Set up HTTPS with a valid TLS certificate before launch

## Known Limitations

1. **No OCR:** Scanned PDFs without embedded text layer produce no chunks. The app warns about this but cannot extract text from images.
2. **Single-server:** SQLite and local ChromaDB are single-process. For multi-worker deployments, switch to PostgreSQL and a hosted vector DB.
3. **No password reset:** The auth system supports registration and login but not email-based password recovery.
4. **No real-time ingestion progress:** Polling-based (every 2 seconds) rather than WebSocket push.
5. **Local embeddings are large:** The sentence-transformers Docker image pulls PyTorch (~2GB). Use `EMBEDDING_PROVIDER=openai` for smaller deployments.
6. **Chat history is append-only:** No edit or delete for individual messages.

## Next Steps

- Add OCR support (Tesseract) for scanned PDFs
- Implement password reset via email
- Add WebSocket for real-time ingestion and chat status
- Support Postgres as a database backend
- Add a cross-encoder reranker stage for retrieval
- PDF viewer with passage highlighting on citation click
- Export conversations as Markdown
- Multi-language support
