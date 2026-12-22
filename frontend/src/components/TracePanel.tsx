import type { ChatMessage, SourceUsed } from "../types";

const SRC: Record<SourceUsed, string> = {
  private_kb: "Private KB",
  web: "External web",
  database: "Database",
  direct: "Direct",
  blocked: "Blocked by guardrail",
  insufficient: "Insufficient evidence",
};

type StepKind = "good" | "weak" | "";

const WEAK = /→ WEAK|Insufficient|SQL rejected|SQL failed|could not answer|cannot answer|blocked|redacted|withheld|UNSUPPORTED/;
const GOOD = /→ GOOD|Answer generation|Direct answer|SQL ran|passed|→ SUPPORTED/;

function stepKind(t: string): StepKind {
  if (WEAK.test(t)) return "weak"; // checked first, so "UNSUPPORTED" is not mistaken for "SUPPORTED"
  if (GOOD.test(t)) return "good";
  return "";
}

interface Props {
  open: boolean;
  onToggle: () => void;
  message?: ChatMessage;
  loading: boolean;
}

export default function TracePanel({ open, onToggle, message, loading }: Props) {
  if (!open) {
    return (
      <aside className="rpanel closed">
        <button className="rtoggle" onClick={onToggle} title="Show decision path" aria-label="Show decision path">
          ‹
        </button>
        <span className="vtext">Decision path</span>
      </aside>
    );
  }
  const trace = message?.trace ?? [];
  const source = message?.source_used;
  return (
    <aside className="rpanel">
      <div className="rhead">
        <h2>Decision path</h2>
        <button className="rtoggle" onClick={onToggle} title="Collapse panel" aria-label="Collapse panel">›</button>
      </div>

      {loading ? (
        <p className="muted">Agent is working… steps appear when the answer is ready.</p>
      ) : !trace.length ? (
        <p className="muted">Ask a question to see how the agent decided where to look: routing, retrieval, grading, web fallback and retries.</p>
      ) : (
        <>
          {source && (
            <p className="rsource">Answer source: <b>{SRC[source]}</b></p>
          )}
          <ol className="steps">
            {trace.map((t, i) => (
              <li key={i} className={stepKind(t)}>
                <span className="n">{i + 1}</span>
                <span>{t}</span>
              </li>
            ))}
          </ol>
          <p className="muted small">Click any earlier answer in the chat to see its path.</p>
        </>
      )}
    </aside>
  );
}
