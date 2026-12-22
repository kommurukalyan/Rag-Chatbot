import { useCallback, useEffect, useRef, useState } from "react";
import { getHealth, sendChat, sendFeedback } from "../api";
import type { AuthUser, ChatMessage, HealthInfo } from "../types";
import Sidebar from "./Sidebar";
import Message from "./Message";
import UploadModal from "./UploadModal";
import TracePanel from "./TracePanel";

const WELCOME: ChatMessage = {
  role: "assistant",
  content:
    "Hi! I'm your IT Support Chatbot. Ask me about VPN, passwords, MFA, software or laptop issues. I search company docs first and only use the web when needed.",
};

interface Props {
  user: AuthUser;
  onLogout: () => void;
  onOpenDashboard: () => void;
}

export default function Chat({ user, onLogout, onOpenDashboard }: Props) {
  const isAdmin = user.role === "admin";
  const [messages, setMessages] = useState<ChatMessage[]>([WELCOME]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [health, setHealth] = useState<HealthInfo | null>(null);
  const [showUpload, setShowUpload] = useState(false);
  const [panelOpen, setPanelOpen] = useState(() => window.innerWidth > 1100);
  const [selected, setSelected] = useState<number | null>(null);
  const endRef = useRef<HTMLDivElement>(null);

  const refreshHealth = useCallback(() => {
    getHealth()
      .then(setHealth)
      .catch(() => setHealth({ ollama: false }));
  }, []);

  useEffect(() => {
    refreshHealth();
    const t = setInterval(refreshHealth, 15000);
    return () => clearInterval(t);
  }, [refreshHealth]);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, loading]);

  const lastWithTrace = messages.map((m) => !!m.trace?.length).lastIndexOf(true);
  const shownIdx = selected ?? lastWithTrace;

  async function ask(q: string) {
    const question = q.trim();
    if (!question || loading) return;
    const assistantIndex = messages.length + 1;
    setMessages((m) => [...m, { role: "user", content: question }]);
    setInput("");
    setLoading(true);
    try {
      const r = await sendChat(question);
      setMessages((m) => [
        ...m,
        {
          role: "assistant",
          content: r.answer,
          source_used: r.source_used,
          trace: r.trace,
          citations: r.citations,
          requestId: r.request_id,
        },
      ]);
      setSelected(assistantIndex);
    } catch (e) {
      const reason = e instanceof Error ? e.message : String(e);
      setMessages((m) => [...m, { role: "assistant", content: `⚠️ ${reason}`, error: true }]);
    } finally {
      setLoading(false);
    }
  }

  async function rate(index: number, rating: 1 | -1) {
    const id = messages[index]?.requestId;
    if (id == null) return;
    try {
      await sendFeedback(id, rating);
      setMessages((m) => m.map((msg, i) => (i === index ? { ...msg, feedback: rating } : msg)));
    } catch {
      /* feedback is best effort: ignore failures */
    }
  }

  return (
    <div className="layout">
      <Sidebar health={health} onPick={ask} disabled={loading} isAdmin={isAdmin} onUploaded={refreshHealth} />
      <main className="chat">
        <header className="chat-header">
          <h2>Ask IT Support</h2>
          <div className="header-actions">
            <span className="who">{user.username}{isAdmin ? " (admin)" : ""}</span>
            {isAdmin && <button className="ghost" onClick={onOpenDashboard}>Dashboard</button>}
            {isAdmin && <button className="ghost" onClick={() => setShowUpload(true)}>＋ Documents</button>}
            <button className="ghost" onClick={() => { setMessages([WELCOME]); setSelected(null); }}>New chat</button>
            <button className="ghost" onClick={onLogout}>Sign out</button>
          </div>
        </header>

        <div className="messages">
          {messages.map((m, i) => (
            <Message key={i} m={m} selected={i === shownIdx}
                     onSelect={() => { setSelected(i); setPanelOpen(true); }}
                     onRate={(rating) => rate(i, rating)} />
          ))}
          {loading && (
            <div className="msg bot">
              <div className="avatar">AI</div>
              <div className="bubble"><span className="typing"><i /><i /><i /></span></div>
            </div>
          )}
          <div ref={endRef} />
        </div>

        <form className="composer" onSubmit={(e) => { e.preventDefault(); ask(input); }}>
          {isAdmin && (
            <button type="button" className="clip" title="Add company document" onClick={() => setShowUpload(true)}>📎</button>
          )}
          <input value={input} onChange={(e) => setInput(e.target.value)}
                 placeholder="Describe your IT issue…" disabled={loading} maxLength={1000} />
          <button type="submit" disabled={loading || !input.trim()}>Send</button>
        </form>
      </main>
      <TracePanel open={panelOpen} onToggle={() => setPanelOpen((v) => !v)}
                  message={messages[shownIdx]} loading={loading} />
      <UploadModal open={showUpload} onClose={() => setShowUpload(false)} onUploaded={refreshHealth} />
    </div>
  );
}
