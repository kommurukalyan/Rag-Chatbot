import ReactMarkdown from "react-markdown";
import type { ChatMessage, SourceUsed } from "../types";

const SOURCE: Record<SourceUsed, { label: string; cls: string }> = {
  private_kb: { label: "Private KB", cls: "kb" },
  web: { label: "External web", cls: "web" },
  database: { label: "Database", cls: "db" },
  direct: { label: "Direct", cls: "direct" },
  blocked: { label: "Blocked", cls: "bad" },
  insufficient: { label: "Insufficient evidence", cls: "bad" },
};

interface Props {
  m: ChatMessage;
  selected: boolean;
  onSelect: () => void;
  onRate?: (rating: 1 | -1) => void;
}

export default function Message({ m, selected, onSelect, onRate }: Props) {
  if (m.role === "user") {
    return (
      <div className="msg user">
        <div className="bubble">{m.content}</div>
      </div>
    );
  }
  const src = m.source_used ? SOURCE[m.source_used] : undefined;
  const clickable = !!m.trace?.length;
  return (
    <div
      className={`msg bot ${clickable ? "selectable" : ""} ${selected ? "selected" : ""}`}
      onClick={() => {
        if (clickable) onSelect();
      }}
    >
      <div className="avatar">AI</div>
      <div className={`bubble ${m.error ? "error" : ""}`}>
        {src && <span className={`badge ${src.cls}`}>{src.label}</span>}
        <ReactMarkdown>{m.content}</ReactMarkdown>

        {m.citations && m.citations.length > 0 && (
          <details className="trace">
            <summary>Sources ({m.citations.length})</summary>
            <ul>
              {m.citations.map((c, i) => (
                <li key={i}>
                  {c.url ? <a href={c.url} target="_blank" rel="noreferrer">{c.source}</a> : <b>{c.source}</b>}
                  <div className="snip">{c.snippet}…</div>
                </li>
              ))}
            </ul>
          </details>
        )}

        {m.requestId != null && onRate && (
          <div className="feedback">
            <button className={m.feedback === 1 ? "on" : ""} title="Helpful" aria-label="Helpful"
                    onClick={(e) => { e.stopPropagation(); onRate(1); }}>👍</button>
            <button className={m.feedback === -1 ? "on" : ""} title="Not helpful" aria-label="Not helpful"
                    onClick={(e) => { e.stopPropagation(); onRate(-1); }}>👎</button>
          </div>
        )}
      </div>
    </div>
  );
}
