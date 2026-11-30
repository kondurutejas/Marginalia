/** TypeScript types for the Marginalia API. */

export interface User {
  id: string;
  email: string;
  created_at: string;
}

export interface DocumentFile {
  id: string;
  filename: string;
  original_filename: string;
  file_size: number;
  page_count: number;
  chunk_count: number;
  status: "pending" | "processing" | "completed" | "failed";
  error_message: string | null;
  created_at: string;
  updated_at: string;
}

export interface Citation {
  document_id: string;
  filename: string;
  page: number;
  snippet: string;
}

export interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  citations: Citation[] | null;
  created_at: string;
}

export interface Chat {
  id: string;
  title: string;
  created_at: string;
  updated_at: string;
  messages: ChatMessage[];
}

export interface ApiError {
  detail: string;
}
