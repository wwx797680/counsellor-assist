export type Role = "admin" | "counsellor";

export type Session = {
  token: string;
  id: string;
  role: Role;
  name: string;
  email: string;
};

export type DocumentRow = {
  id: string;
  filename: string;
  status: "pending" | "processing" | "ready" | "failed";
  error: string | null;
  page_count: number | null;
  chunk_count: number;
  created_at: string;
  updated_at: string;
};

export type Source = {
  chunk_id: string;
  document_id: string;
  document: string;
  page: number;
  snippet: string;
  passage: string;
  score: number;
};

export type ChatMessage = {
  role: "user" | "assistant";
  content: string;
  created_at: string;
  refused?: boolean;
  sources: Source[];
};

export type ConversationSummary = {
  id: string;
  title: string;
  updated_at: string;
  message_count: number;
};

export type Conversation = {
  id: string;
  title: string;
  messages: ChatMessage[];
};

export type Enquiry = {
  id: string;
  student_name: string;
  email: string;
  phone: string;
  nationality: string;
  course: string;
  intake: string;
  status: string;
  assigned_counsellor_id: string;
  assigned_counsellor_name: string;
  note_count: number;
  created_at: string;
  updated_at: string;
  notes?: Note[];
  status_history?: StatusEvent[];
};

export type Note = {
  author_id: string;
  author_name: string;
  text: string;
  created_at: string;
};

export type StatusEvent = {
  status: string;
  changed_at: string;
  changed_by: string;
};

export type EnquiryPage = {
  items: Enquiry[];
  page: number;
  page_size: number;
  total: number;
};

export type Facets = {
  statuses: string[];
  courses: string[];
  nationalities: string[];
  counsellors: { id: string; name: string }[];
};

export type Stats = {
  count_by_status: { status: string; count: number }[];
  new_per_week: { week_start: string; count: number }[];
  top_courses: { course: string; count: number }[];
  average_days_new_to_applied: number | null;
  new_to_applied_sample_size: number;
};

export type Counsellor = { id: string; name: string; email: string };
