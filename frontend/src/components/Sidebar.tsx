import type { HealthInfo } from "../types";
import UploadForm from "./UploadForm";

const PROVIDERS: Record<string, string> = {
  ollama: "Local (Ollama)",
  anthropic: "Claude",
  openai: "OpenAI",
  groq: "Groq",
};

const DEMOS: string[] = [
  "How do I connect to the company VPN from home?",
  "Can IT support ask me to share my MFA code?",
  "What is the latest Microsoft Teams outage guidance?",
  "My work communication app is acting strange after the new update. What should I do?",
  "How many tickets are still open, by priority?",
  "Which software licences renew in the next 30 days?",
  "Hello!",
];

function dbLabel(db: boolean | null | undefined): { text: string; cls: string } {
  if (db === undefined) return { text: "—", cls: "off" };
  if (db === null) return { text: "not configured", cls: "off" };
  return db ? { text: "connected", cls: "ok" } : { text: "offline", cls: "bad" };
}

interface Props {
  health: HealthInfo | null;
  onPick: (question: string) => void;
  disabled: boolean;
  isAdmin: boolean;
  onUploaded?: () => void;
}

export default function Sidebar({ health, onPick, disabled, isAdmin, onUploaded }: Props) {
  const llm = health?.provider ? PROVIDERS[health.provider] : "—";
  const database = dbLabel(health?.database);

  return (
    <aside className="sidebar">
      <div className="brand">
        <div className="logo">IT</div>
        <div>
          <h1>IT Support Chatbot</h1>
          <p>Agentic RAG</p>
        </div>
      </div>

      <section className="card">
        <h2>System</h2>
        <ul className="status">
          <li>LLM: <b>{llm}</b></li>
          <li>Model: <b>{health?.model ?? "—"}</b></li>
          <li>
            <span className={`dot ${health?.ollama ? "ok" : "bad"}`} />
            Ollama {health?.provider && health.provider !== "ollama" ? "(embeddings) " : ""}
            {health?.ollama ? "online" : "offline"}
          </li>
          <li>
            <span className={`dot ${database.cls}`} />
            Database {database.text}
          </li>
          <li>KB chunks: <b>{health?.kb_chunks ?? "—"}</b></li>
        </ul>
      </section>

      <section className="card">
        <h2>Try a demo question</h2>
        <div className="demos">
          {DEMOS.map((d) => (
            <button key={d} disabled={disabled} onClick={() => onPick(d)}>
              {d}
            </button>
          ))}
        </div>
      </section>

      {isAdmin && (
        <section className="card">
          <h2>Add Company Document</h2>
          <UploadForm onUploaded={onUploaded} />
        </section>
      )}
    </aside>
  );
}
