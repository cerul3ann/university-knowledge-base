export interface User {
  id: string;
  username: string;
}

export interface LoginResponse {
  access_token: string;
  token_type: string;
  user: User;
}

export type DocumentStatus = "uploading" | "indexing" | "ready" | "error";

export interface DocumentItem {
  id: string;
  file_name: string;
  uploaded_at: string;
  status: DocumentStatus;
  error_message: string | null;
}

export interface SearchResultItem {
  chunk_id: string;
  file_name: string;
  page: number;
  text: string;
  score: number;
}

export interface SearchResponse {
  results: SearchResultItem[];
  total: number;
  page: number;
  limit: number;
  total_pages: number;
}

export interface SearchHistoryItem {
  query: string;
  created_at: string;
  results_count: number;
}

/** Client-side upload state for a single file being processed. */
export interface UploadItem {
  name: string;
  /** uploading: request in flight; the other states mirror the server status. */
  status: DocumentStatus;
  progress: number;
  error: string | null;
}
