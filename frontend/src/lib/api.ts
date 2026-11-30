/** API client for the Marginalia backend. */

import type { User, DocumentFile, Chat, Citation } from "@/types";

const BASE = "/api";

class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    credentials: "include",
    headers: { "Content-Type": "application/json", ...init?.headers },
    ...init,
  });

  if (!res.ok) {
    const body = await res.json().catch(() => ({ detail: res.statusText }));
    throw new ApiError(body.detail || "Request failed", res.status);
  }

  return res.json();
}

// ── Auth ──────────────────────────────────────
export async function register(email: string, password: string): Promise<User> {
  return request<User>("/auth/register", {
    method: "POST",
    body: JSON.stringify({ email, password }),
  });
}

export async function login(email: string, password: string): Promise<User> {
  return request<User>("/auth/login", {
    method: "POST",
    body: JSON.stringify({ email, password }),
  });
}

export async function logout(): Promise<void> {
  await request("/auth/logout", { method: "POST" });
}

export async function getMe(): Promise<User> {
  return request<User>("/auth/me");
}

// ── Documents ─────────────────────────────────
export async function uploadDocument(file: File): Promise<DocumentFile> {
  const form = new FormData();
  form.append("file", file);

  const res = await fetch(`${BASE}/documents`, {
    method: "POST",
    credentials: "include",
    body: form,
  });

  if (!res.ok) {
    const body = await res.json().catch(() => ({ detail: res.statusText }));
    throw new ApiError(body.detail || "Upload failed", res.status);
  }

  return res.json();
}

export async function listDocuments(): Promise<{ documents: DocumentFile[]; total: number }> {
  return request("/documents");
}

export async function getDocumentStatus(id: string): Promise<{
  id: string;
  status: string;
  page_count: number;
  chunk_count: number;
  error_message: string | null;
}> {
  return request(`/documents/${id}/status`);
}

export async function deleteDocument(id: string): Promise<void> {
  await request(`/documents/${id}`, { method: "DELETE" });
}

// ── Chat ──────────────────────────────────────
export interface ChatStreamCallbacks {
  onCitations: (citations: Citation[]) => void;
  onToken: (text: string) => void;
  onDone: (data: { chat_id: string; message_id: string }) => void;
  onError: (error: string) => void;
}

export async function sendChatMessage(
  question: string,
  callbacks: ChatStreamCallbacks,
  chatId?: string,
  documentIds?: string[],
): Promise<void> {
  const res = await fetch(`${BASE}/chat`, {
    method: "POST",
    credentials: "include",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      question,
      chat_id: chatId || null,
      document_ids: documentIds || null,
    }),
  });

  if (!res.ok) {
    const body = await res.json().catch(() => ({ detail: res.statusText }));
    callbacks.onError(body.detail || "Chat request failed");
    return;
  }

  const reader = res.body?.getReader();
  if (!reader) {
    callbacks.onError("No response stream");
    return;
  }

  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;

    buffer += decoder.decode(value, { stream: true });
    const lines = buffer.split("\n");
    buffer = lines.pop() || "";

    for (const line of lines) {
      if (line.startsWith("event: ")) {
        const eventType = line.slice(7).trim();
        // The next line with "data: " contains the payload
        continue;
      }
      if (line.startsWith("data: ")) {
        const data = line.slice(6);
        // We need the event type from the previous line, so parse SSE properly
        // SSE format: event: X\ndata: Y\n\n
        try {
          // Try to determine event type from context
          const parsed = JSON.parse(data);
          if (Array.isArray(parsed)) {
            callbacks.onCitations(parsed);
          } else if (parsed.text !== undefined) {
            callbacks.onToken(parsed.text);
          } else if (parsed.chat_id !== undefined) {
            callbacks.onDone(parsed);
          } else if (parsed.detail !== undefined) {
            callbacks.onError(parsed.detail);
          }
        } catch {
          // Non-JSON data, skip
        }
      }
    }
  }
}

export async function listChats(): Promise<{ chats: Chat[]; total: number }> {
  return request("/chats");
}

export async function getChat(id: string): Promise<Chat> {
  return request(`/chats/${id}`);
}

export { ApiError };
