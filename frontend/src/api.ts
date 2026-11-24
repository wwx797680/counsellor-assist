import type {
  Conversation,
  ConversationSummary,
  Counsellor,
  DocumentRow,
  Enquiry,
  EnquiryPage,
  Facets,
  Session,
  Source,
  Stats,
} from "./types";

const BASE = import.meta.env.VITE_API_URL ?? "/api";

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

function token(): string | null {
  const raw = localStorage.getItem("ca_session");
  if (!raw) return null;
  try {
    return (JSON.parse(raw) as Session).token;
  } catch {
    return null;
  }
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const headers = new Headers(options.headers);
  const auth = token();
  if (auth) headers.set("Authorization", `Bearer ${auth}`);
  if (options.body && !(options.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  const response = await fetch(`${BASE}${path}`, { ...options, headers });
  if (response.status === 401 && !path.startsWith("/auth/login")) {
    localStorage.removeItem("ca_session");
    window.dispatchEvent(new Event("ca:unauthorized"));
  }
  if (!response.ok) {
    let message = response.statusText;
    try {
      const body = await response.json();
      message = body?.error?.message || message;
    } catch {
      message = await response.text();
    }
    throw new ApiError(response.status, message);
  }
  if (response.status === 204) return undefined as T;
  return response.json() as Promise<T>;
}

export function login(email: string, password: string): Promise<Session> {
  return request<Session>("/auth/login", {
    method: "POST",
    body: JSON.stringify({ email, password }),
  });
}

export function listDocuments(): Promise<DocumentRow[]> {
  return request("/documents");
}

export function uploadDocument(file: File, onProgress: (percent: number) => void): Promise<DocumentRow> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", `${BASE}/documents`);
    const auth = token();
    if (auth) xhr.setRequestHeader("Authorization", `Bearer ${auth}`);
    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable) onProgress(Math.round((event.loaded / event.total) * 100));
    };
    xhr.onerror = () => reject(new ApiError(0, "Upload failed before the server responded"));
    xhr.onload = () => {
      const body = xhr.responseText ? JSON.parse(xhr.responseText) : {};
      if (xhr.status >= 200 && xhr.status < 300) {
        resolve(body as DocumentRow);
        return;
      }
      reject(new ApiError(xhr.status, body?.error?.message || "Upload failed"));
    };
    const form = new FormData();
    form.append("file", file);
    xhr.send(form);
  });
}

export function deleteDocument(id: string): Promise<{ deleted: boolean }> {
  return request(`/documents/${id}`, { method: "DELETE" });
}

export function ask(payload: {
  question: string;
  conversation_id?: string;
  document_ids?: string[];
}): Promise<{ answer: string; refused: boolean; conversation_id: string; sources: Source[] }> {
  return request("/chat/ask", { method: "POST", body: JSON.stringify(payload) });
}

export function listConversations(): Promise<ConversationSummary[]> {
  return request("/conversations");
}

export function getConversation(id: string): Promise<Conversation> {
  return request(`/conversations/${id}`);
}

export function listEnquiries(params: URLSearchParams): Promise<EnquiryPage> {
  const query = params.toString();
  return request(`/enquiries${query ? `?${query}` : ""}`);
}

export function getEnquiry(id: string): Promise<Enquiry> {
  return request(`/enquiries/${id}`);
}

export function createEnquiry(payload: Record<string, string>): Promise<Enquiry> {
  return request("/enquiries", { method: "POST", body: JSON.stringify(payload) });
}

export function updateEnquiry(id: string, payload: Record<string, string>): Promise<Enquiry> {
  return request(`/enquiries/${id}`, { method: "PATCH", body: JSON.stringify(payload) });
}

export function enquiryFacets(): Promise<Facets> {
  return request("/enquiries/facets");
}

export function listCounsellors(): Promise<Counsellor[]> {
  return request("/users/counsellors");
}

export function enquiryStats(): Promise<Stats> {
  return request("/stats/enquiries");
}
