export type SourceUsed = "private_kb" | "web" | "direct" | "database" | "blocked" | "insufficient";

export interface Citation {
  source: string;
  url?: string;
  snippet: string;
}

export interface ChatResponse {
  answer: string;
  source_used: SourceUsed;
  trace: string[];
  citations: Citation[];
  request_id: number | null;
}

export interface HealthInfo {
  ollama: boolean;
  status?: string;
  provider?: "ollama" | "anthropic" | "openai" | "groq";
  model?: string;
  embedding_model?: string;
  kb_chunks?: number;
  database?: boolean | null;
}

export interface UploadResult {
  filename: string;
  chunks_added: number;
}

export interface AuthUser {
  token: string;
  username: string;
  role: "user" | "admin";
}

export interface ChatMessage {
  role: "user" | "assistant";
  content: string;
  source_used?: SourceUsed;
  trace?: string[];
  citations?: Citation[];
  error?: boolean;
  requestId?: number | null;
  feedback?: 1 | -1;
}

// ---- dashboard ----
export interface DayPoint {
  day: string;
  questions: number;
  blocked: number;
  errors: number;
}

export interface EvalFailure {
  id: string;
  category: string;
  problems: string[];
}

export interface EvalRun {
  id: number;
  ts: string;
  label: string;
  provider: string;
  model: string;
  total: number;
  passed: number;
  pass_rate: number;
  by_category: Record<string, { total: number; passed: number }>;
  failures?: EvalFailure[];
}

export interface Metrics {
  days: number;
  totals: {
    questions: number;
    users: number;
    blocked: number;
    errors: number;
    avg_latency_ms: number;
    p95_latency_ms: number;
    tokens_in: number;
    tokens_out: number;
    llm_calls: number;
    cost_usd: number;
  };
  by_day: DayPoint[];
  by_source: { source: string; count: number }[];
  latency_by_source: { source: string; avg_ms: number }[];
  top_users: { username: string; questions: number; tokens: number }[];
  guardrails: { kind: string; count: number }[];
  feedback: { up: number; down: number };
  recent: { ts: string; username: string; source: string; latency_ms: number; question: string }[];
  evals: EvalRun[];
}
