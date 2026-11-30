/** Documents page — library with drag-and-drop upload, progress, and delete. */

import { useState, useEffect, useCallback, useRef } from "react";
import type { DocumentFile } from "@/types";
import * as api from "@/lib/api";
import "./Documents.css";

export default function Documents() {
  const [documents, setDocuments] = useState<DocumentFile[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [uploading, setUploading] = useState(false);
  const [dragActive, setDragActive] = useState(false);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const pollTimers = useRef<Map<string, ReturnType<typeof setInterval>>>(new Map());

  const fetchDocs = useCallback(async () => {
    try {
      const { documents: docs } = await api.listDocuments();
      setDocuments(docs);
      setError("");

      // Poll any in-progress docs
      for (const doc of docs) {
        if ((doc.status === "pending" || doc.status === "processing") && !pollTimers.current.has(doc.id)) {
          const timer = setInterval(async () => {
            try {
              const status = await api.getDocumentStatus(doc.id);
              setDocuments((prev) =>
                prev.map((d) =>
                  d.id === doc.id
                    ? { ...d, status: status.status as DocumentFile["status"], page_count: status.page_count, chunk_count: status.chunk_count, error_message: status.error_message }
                    : d
                )
              );
              if (status.status === "completed" || status.status === "failed") {
                clearInterval(pollTimers.current.get(doc.id));
                pollTimers.current.delete(doc.id);
              }
            } catch {
              // ignore polling errors
            }
          }, 2000);
          pollTimers.current.set(doc.id, timer);
        }
      }
    } catch (err: any) {
      setError(err.message || "Failed to load documents");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchDocs();
    return () => {
      pollTimers.current.forEach(clearInterval);
    };
  }, [fetchDocs]);

  const handleUpload = async (files: FileList | File[]) => {
    setUploading(true);
    setError("");
    for (const file of Array.from(files)) {
      try {
        await api.uploadDocument(file);
      } catch (err: any) {
        setError(err.message || `Failed to upload ${file.name}`);
      }
    }
    setUploading(false);
    fetchDocs();
  };

  const handleDelete = async (id: string) => {
    try {
      await api.deleteDocument(id);
      setDocuments((prev) => prev.filter((d) => d.id !== id));
    } catch (err: any) {
      setError(err.message || "Failed to delete document");
    }
  };

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    setDragActive(false);
    if (e.dataTransfer.files.length) handleUpload(e.dataTransfer.files);
  };

  const handleDragOver = (e: React.DragEvent) => {
    e.preventDefault();
    setDragActive(true);
  };

  const formatSize = (bytes: number) => {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1048576) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / 1048576).toFixed(1)} MB`;
  };

  return (
    <div className="page-container">
      <header className="docs-header">
        <h2>Your documents</h2>
        <p className="docs-subtitle">Upload PDFs to build your searchable knowledge base.</p>
      </header>

      {/* Upload zone */}
      <div
        className={`upload-zone ${dragActive ? "drag-active" : ""}`}
        onDrop={handleDrop}
        onDragOver={handleDragOver}
        onDragLeave={() => setDragActive(false)}
        onClick={() => fileInputRef.current?.click()}
        role="button"
        tabIndex={0}
        aria-label="Upload PDF files"
        onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") fileInputRef.current?.click(); }}
      >
        <input
          ref={fileInputRef}
          type="file"
          accept=".pdf,application/pdf"
          multiple
          className="sr-only"
          onChange={(e) => e.target.files && handleUpload(e.target.files)}
          aria-hidden="true"
        />
        <svg width="32" height="32" viewBox="0 0 32 32" fill="none" aria-hidden="true" className="upload-icon">
          <path d="M16 4v18M9 11l7-7 7 7" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"/>
          <path d="M4 22v4a2 2 0 002 2h20a2 2 0 002-2v-4" stroke="currentColor" strokeWidth="2" strokeLinecap="round"/>
        </svg>
        <span className="upload-text">
          {uploading ? "Uploading..." : "Drop PDFs here, or click to browse"}
        </span>
        <span className="upload-hint">PDF files, up to 50 MB each</span>
      </div>

      {error && (
        <div className="docs-error" role="alert">
          {error}
        </div>
      )}

      {/* Document list */}
      {loading ? (
        <div className="docs-skeleton" aria-busy="true">
          {[1, 2, 3].map((i) => (
            <div key={i} className="card skeleton" style={{ height: 72 }} />
          ))}
        </div>
      ) : documents.length === 0 ? (
        <div className="docs-empty">
          <p>No documents yet.</p>
          <p className="docs-empty-hint">Upload your first PDF to get started.</p>
        </div>
      ) : (
        <ul className="docs-list" aria-label="Uploaded documents">
          {documents.map((doc) => (
            <li key={doc.id} className="doc-item card">
              <div className="doc-info">
                <span className="doc-name" title={doc.original_filename}>
                  {doc.original_filename}
                </span>
                <span className="doc-meta">
                  {formatSize(doc.file_size)}
                  {doc.page_count > 0 && ` · ${doc.page_count} pages`}
                  {doc.chunk_count > 0 && ` · ${doc.chunk_count} chunks`}
                </span>
              </div>

              <div className="doc-actions">
                <span
                  className={`badge badge-${
                    doc.status === "completed"
                      ? "success"
                      : doc.status === "failed"
                      ? "error"
                      : "warning"
                  }`}
                >
                  {doc.status}
                </span>
                <button
                  onClick={() => handleDelete(doc.id)}
                  className="btn btn-ghost btn-sm"
                  aria-label={`Delete ${doc.original_filename}`}
                >
                  <svg width="16" height="16" viewBox="0 0 16 16" fill="none" aria-hidden="true">
                    <path d="M2 4h12M5.333 4V2.667a1.333 1.333 0 011.334-1.334h2.666a1.333 1.333 0 011.334 1.334V4m2 0v9.333a1.333 1.333 0 01-1.334 1.334H4.667a1.333 1.333 0 01-1.334-1.334V4h9.334z" stroke="currentColor" strokeWidth="1.2" strokeLinecap="round" strokeLinejoin="round"/>
                  </svg>
                </button>
              </div>

              {doc.error_message && (
                <div className="doc-error">{doc.error_message}</div>
              )}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
