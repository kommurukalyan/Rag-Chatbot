import { useCallback, useEffect, useState } from "react";
import { getMetrics } from "../api";
import { GUARDRAIL_LABEL, SOURCE_LABEL } from "../labels";
import type { Metrics } from "../types";
import { BarList, LineChart } from "./Charts"

interface Props {
  onBack: () => void;
}

const fmtNum = (n: number) => n.toLocaleString();
const fmtMs = (ms: number) => (ms >= 1000 ? `${(ms / 1000).toFixed(1)} s` : `${ms} ms`);
const label = (map: Record<string, string>, key: string) => map[key] ?? key;

function Kpi({ title, value, sub }: { title: string; value: string; sub?: string }) {
  return (
    <div className="kpi">
      <div className="k-label">{title}</div>
      <div className="k-value">{value}</div>
      {sub && <div className="k-sub">{sub}</div>}
    </div>
  );
}

export default function Dashboard({ onBack }: Props) {
  const [days, setDays] = useState(7);
  const [data, setData] = useState<Metrics | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const load = useCallback(() => {
    setLoading(true);
    setError("");
    getMetrics(days)
      .then(setData)
      .catch((e: unknown) => setError(e instanceof Error ? e.message : String(e)))
      .finally(() => setLoading(false));
  }, [days]);

  useEffect(() => {
    load();
  }, [load]);

  const t = data?.totals;
  const rated = data ? data.feedback.up + data.feedback.down : 0;
  const latest = data?.evals[0];

  return (
    <div className="dash">
      <div className="dash-head">
        <h1>Usage dashboard</h1>
        <div className="dash-actions">
          {[7, 30].map((d) => (
            <button key={d} className={`ghost ${days === d ? "on" : ""}`} onClick={() => setDays(d)}>
              Last {d} days
            </button>
          ))}
          <button className="ghost" onClick={load} disabled={loading}>{loading ? "Loading…" : "Refresh"}</button>
          <button className="ghost" onClick={onBack}>Back to chat</button>
        </div>
      </div>

      {error && <p className="form-error" role="alert">{error}</p>}
      {!data && !error && <p className="empty">Loading…</p>}

      {data && t && (
        <>
          <div className="kpis">
            <Kpi title="Questions" value={fmtNum(t.questions)} sub={`${t.users} active user${t.users === 1 ? "" : "s"}`} />
            <Kpi title="Average response time" value={fmtMs(t.avg_latency_ms)} sub={`95% faster than ${fmtMs(t.p95_latency_ms)}`} />
            <Kpi title="Tokens used" value={fmtNum(t.tokens_in + t.tokens_out)} sub={`${fmtNum(t.tokens_in)} in · ${fmtNum(t.tokens_out)} out · ${fmtNum(t.llm_calls)} model calls`} />
            <Kpi title="Estimated cost" value={`$${t.cost_usd.toFixed(2)}`} sub={t.cost_usd === 0 ? "local model, or prices not set" : "from your price settings"} />
            <Kpi title="Blocked by guardrails" value={fmtNum(t.blocked)} sub={t.questions ? `${((t.blocked / t.questions) * 100).toFixed(1)}% of questions` : "—"} />
            <Kpi title="Errors" value={fmtNum(t.errors)} sub={t.questions ? `${((t.errors / t.questions) * 100).toFixed(1)}% of questions` : "—"} />
            <Kpi title="Helpful answers" value={rated ? `${Math.round((data.feedback.up / rated) * 100)}%` : "—"} sub={`${data.feedback.up} up · ${data.feedback.down} down`} />
          </div>

          <div className="panels">
            <section className="panel wide">
              <h2>Questions per day</h2>
              <LineChart
                labels={data.by_day.map((d) => d.day.slice(5))}
                series={[
                  { name: "Questions", values: data.by_day.map((d) => d.questions), cls: "q" },
                  { name: "Blocked", values: data.by_day.map((d) => d.blocked), cls: "b" },
                ]}
              />
              <div className="legend">
                <span><i className="sw-q" />Questions</span>
                <span><i className="sw-b" />Blocked</span>
              </div>
            </section>

            <section className="panel">
              <h2>Where answers came from</h2>
              <BarList items={data.by_source.map((s) => ({ label: label(SOURCE_LABEL, s.source), value: s.count }))} />
            </section>

            <section className="panel">
              <h2>Average response time by source</h2>
              <BarList items={data.latency_by_source.map((s) => ({ label: label(SOURCE_LABEL, s.source), value: s.avg_ms }))} format={fmtMs} />
            </section>

            <section className="panel">
              <h2>Guardrail and security events</h2>
              <BarList items={data.guardrails.map((g) => ({ label: label(GUARDRAIL_LABEL, g.kind), value: g.count }))} />
            </section>

            <section className="panel">
              <h2>Top users</h2>
              {data.top_users.length ? (
                <table className="data">
                  <thead><tr><th>User</th><th>Questions</th><th>Tokens</th></tr></thead>
                  <tbody>
                    {data.top_users.map((u) => (
                      <tr key={u.username}><td>{u.username}</td><td>{u.questions}</td><td>{fmtNum(u.tokens)}</td></tr>
                    ))}
                  </tbody>
                </table>
              ) : <p className="empty">No data yet.</p>}
            </section>

            <section className="panel wide">
              <h2>Answer quality (evals)</h2>
              {latest ? (
                <>
                  <div className="big-rate">{Math.round(latest.pass_rate * 100)}% passed</div>
                  <p className="empty">
                    Run #{latest.id} · {latest.label} · {latest.provider}:{latest.model} · {latest.ts} UTC · {latest.passed}/{latest.total} cases
                  </p>
                  <BarList
                    items={Object.entries(latest.by_category).map(([k, v]) => ({ label: k, value: Math.round((v.passed / v.total) * 100) }))}
                    format={(n) => `${n}%`}
                  />
                  {latest.failures && latest.failures.length > 0 && (
                    <>
                      <h2 style={{ marginTop: 14 }}>Failing cases in the latest run</h2>
                      <ul className="fail-list">
                        {latest.failures.map((f) => (
                          <li key={f.id}><b>{f.id}</b> ({f.category}): {f.problems.join("; ")}</li>
                        ))}
                      </ul>
                    </>
                  )}
                  {data.evals.length > 1 && (
                    <>
                      <h2 style={{ marginTop: 14 }}>Pass rate over recent runs</h2>
                      <BarList
                        items={data.evals.map((r) => ({ label: `#${r.id} ${r.label}`, value: Math.round(r.pass_rate * 100) }))}
                        format={(n) => `${n}%`}
                      />
                    </>
                  )}
                </>
              ) : (
                <p className="empty">No eval runs yet. Run <code>uv run python -m backend.evals</code> in the backend folder.</p>
              )}
            </section>

            <section className="panel wide">
              <h2>Recent questions (personal details are redacted)</h2>
              {data.recent.length ? (
                <table className="data">
                  <thead><tr><th>Time (UTC)</th><th>User</th><th>Source</th><th>Time taken</th><th>Question</th></tr></thead>
                  <tbody>
                    {data.recent.map((r, i) => (
                      <tr key={i}>
                        <td>{r.ts}</td><td>{r.username}</td><td>{label(SOURCE_LABEL, r.source)}</td>
                        <td>{fmtMs(r.latency_ms)}</td><td>{r.question || "—"}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              ) : <p className="empty">No questions yet.</p>}
            </section>
          </div>
        </>
      )}
    </div>
  );
}
