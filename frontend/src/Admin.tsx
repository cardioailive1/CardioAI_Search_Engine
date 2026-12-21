import { useCallback, useEffect, useRef, useState } from "react";
import { api, usd, setToken } from "./api";
import { Icon, I, ThemeToggle, Brand, Toast, Pill, Hl } from "./ui";

const TABS: [string, string, string][] = [["overview", "Overview", I.home], ["leads", "Leads", I.users], ["approvals", "Approvals", I.check], ["ads", "Ads", I.ads], ["billing", "Billing", I.card], ["agents", "Agents", I.bot], ["audit", "Audit log", I.log]];
const STAGES = ["new", "contacted", "engaged", "meeting", "proposal", "won", "lost"];

export default function Admin({ tab }: { tab: string }) {
  const [dash, setDash] = useState<any>(null); const [toast, setToast] = useState(""); const [k, setK] = useState(0); const [cmd, setCmd] = useState(false);
  const refresh = useCallback(() => { api("/api/dashboard").then(setDash).catch(() => {}); setK(x => x + 1); }, []);
  useEffect(() => { refresh(); }, [tab]);
  useEffect(() => {
    const h = (e: KeyboardEvent) => { if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") { e.preventDefault(); setCmd(true); } if (e.key === "Escape") setCmd(false); };
    addEventListener("keydown", h); return () => removeEventListener("keydown", h);
  }, []);
  const say = (m: string) => setToast(m);
  return (
    <div className="shell">
      <nav className="side" aria-label="Main">
        <Brand sub="Growth" />
        {TABS.map(([id, label, icon]) => (
          <button key={id} className={"nav" + (tab === id ? " on" : "")} onClick={() => (location.hash = "#/admin/" + id)} aria-current={tab === id ? "page" : undefined}>
            <Icon d={icon} />{label}{id === "approvals" && dash?.pending_actions > 0 && <span className="badge">{dash.pending_actions}</span>}
          </button>
        ))}
        <div className="spacer" />
        <button className="nav" onClick={() => setCmd(true)}><Icon d={I.search} />Search <span className="kbd" style={{ position: "static", marginLeft: "auto" }}>Ctrl K</span></button>
        <div className="foot" style={{ display: "flex", gap: 8, padding: "8px 4px" }}>
          <ThemeToggle /><button className="btn ghost" style={{ flex: 1 }} onClick={() => { setToken(""); location.hash = "#/"; }}><Icon d={I.out} /> Sign out</button>
        </div>
      </nav>
      <main className="main" key={tab + k}>
        {tab === "overview" && <Overview d={dash} />}
        {tab === "leads" && <Leads say={say} refresh={refresh} />}
        {tab === "approvals" && <Approvals say={say} refresh={refresh} />}
        {tab === "ads" && <Ads d={dash} />}
        {tab === "billing" && <Billing say={say} refresh={refresh} />}
        {tab === "agents" && <Agents say={say} refresh={refresh} />}
        {tab === "audit" && <Audit />}
      </main>
      {cmd && <Palette onClose={() => setCmd(false)} />}
      {toast && <Toast msg={toast} onDone={() => setToast("")} />}
    </div>
  );
}

const Head = ({ t, s }: { t: string; s?: string }) => <><h2>{t}</h2>{s && <p className="muted" style={{ margin: 0 }}>{s}</p>}</>;
const Kpi = ({ v, l, tone }: { v: any; l: string; tone?: string }) => <div className="card kpi"><div className={"v " + (tone || "")}>{v}</div><div className="l">{l}</div></div>;
function Bars({ data, order }: { data: Record<string, number>; order?: string[] }) {
  const keys = order || Object.keys(data); const max = Math.max(1, ...keys.map(k => data[k] || 0));
  return <>{keys.map(k => <div className="bar" key={k}><span style={{ textTransform: "capitalize" }}>{k}</span><i style={{ width: ((data[k] || 0) / max) * 100 + "%" }} /><b>{data[k] || 0}</b></div>)}</>;
}

function Overview({ d }: { d: any }) {
  if (!d) return <p className="muted">Loading…</p>;
  return (
    <>
      <Head t="Overview" s="Everything the agents did since you last looked." />
      <div className="kpis">
        <Kpi v={d.leads.hot} l="Hot leads (score 70+)" tone="hot" /><Kpi v={d.leads.new_7d} l="New leads, 7 days" /><Kpi v={usd(d.pipeline_cents)} l="Open pipeline" />
        <Kpi v={usd(d.billing.outstanding_cents)} l="Invoices outstanding" /><Kpi v={usd(d.billing.overdue_cents)} l={`Overdue (${d.billing.overdue_count})`} tone={d.billing.overdue_cents ? "hot" : ""} />
        <Kpi v={d.ads.cpl_cents == null ? "–" : usd(d.ads.cpl_cents)} l="Ad cost per lead" />
      </div>
      {!d.outbound.live_sending && <div className="card panel" style={{ marginBottom: 14 }}><b>Dry-run mode.</b> <span className="muted">No email key is set, so approved emails are recorded but not delivered. Add RESEND_API_KEY on Render to send for real.</span></div>}
      {!d.outbound.live_payments && <div className="card panel" style={{ marginBottom: 14 }}><b>Payments not connected.</b> <span className="muted">Invoice links open a holding page until STRIPE_SECRET_KEY is set.</span></div>}
      <div className="two">
        <div className="card panel"><h3>Pipeline</h3><Bars data={d.leads.by_stage} order={STAGES} /></div>
        <div className="card panel"><h3>Where leads come from</h3>{Object.keys(d.leads.by_source).length ? <Bars data={d.leads.by_source} /> : <p className="muted">No leads yet.</p>}</div>
        <div className="card panel"><h3>What people search for (7 days)</h3>{d.search.top.length ? d.search.top.map(([q, n]: any) => <div className="bar" key={q} style={{ gridTemplateColumns: "1fr 36px" }}><span>{q}</span><b>{n}</b></div>) : <p className="muted">No searches yet.</p>}</div>
        <div className="card panel"><h3>Searches with no result</h3><p className="muted" style={{ marginTop: -6 }}>Content to write next.</p>{d.search.zero_results.length ? d.search.zero_results.map(([q, n]: any) => <div className="bar" key={q} style={{ gridTemplateColumns: "1fr 36px" }}><span>{q}</span><b>{n}</b></div>) : <p className="muted">None. Good.</p>}</div>
      </div>
    </>
  );
}

function Leads({ say, refresh }: { say: (m: string) => void; refresh: () => void }) {
  const [rows, setRows] = useState<any[] | null>(null); const [f, setF] = useState("");
  const load = () => api("/api/leads" + (f ? `?stage=${f}` : "")).then(setRows);
  useEffect(() => { load(); }, [f]);
  const move = async (id: number, stage: string) => { await api(`/api/leads/${id}`, { method: "PATCH", body: { stage } }); say("Stage updated"); load(); refresh(); };
  return (
    <>
      <Head t="Leads" s="Ranked by fit. The score shows its reasons on hover." />
      <div className="chips" style={{ justifyContent: "flex-start", margin: "14px 0" }}>{["", ...STAGES].map(s => <button key={s} className={"chip" + (f === s ? " on" : "")} onClick={() => setF(s)}>{s || "All"}</button>)}</div>
      <div className="card scroll"><table>
        <thead><tr><th>Score</th><th>Lead</th><th>Interest</th><th>Source</th><th>Stage</th><th>Next action</th></tr></thead>
        <tbody>{rows?.map(l => (
          <tr key={l.id}>
            <td title={(l.reasons || []).join(", ")}><span className={"score " + (l.score >= 70 ? "hot" : "")}>{l.score}</span></td>
            <td><b>{l.name || l.email}</b><div className="muted" style={{ fontSize: 13 }}>{[l.title, l.org].filter(Boolean).join(" · ")} {l.unsubscribed && <Pill tone="bad">unsubscribed</Pill>}</div></td>
            <td>{l.interest || "–"}</td><td><Pill>{l.source}</Pill></td>
            <td><select value={l.stage} onChange={e => move(l.id, e.target.value)} style={{ width: 130, padding: "5px 8px" }}>{STAGES.map(s => <option key={s}>{s}</option>)}</select></td>
            <td className="muted">{l.next_action}</td>
          </tr>))}</tbody></table>
        {rows && !rows.length && <p className="muted" style={{ padding: 20 }}>No leads here yet. They appear when someone uses the form on the search page or an ad webhook fires.</p>}
      </div>
    </>
  );
}

function Approvals({ say, refresh }: { say: (m: string) => void; refresh: () => void }) {
  const [rows, setRows] = useState<any[] | null>(null);
  const load = () => api("/api/actions?status=pending").then(setRows);
  useEffect(() => { load(); }, []);
  const go = async (id: number, verb: string) => { try { const a = await api(`/api/actions/${id}/${verb}`, { method: "POST" }); say(verb === "reject" ? "Rejected" : `Done (${a.status.replace("_", " ")})`); } catch (e: any) { say(e.message); } load(); refresh(); };
  return (
    <>
      <Head t="Approvals" s="Nothing leaves the building, spends money or gets invoiced until you say so (unless you switch an agent to auto)." />
      <div style={{ marginTop: 16 }}>
        {rows?.map(a => (
          <div key={a.id} className="card act">
            <div style={{ display: "flex", gap: 8, alignItems: "center", flexWrap: "wrap" }}><Pill tone="bl">{a.agent}</Pill><Pill>{a.kind.replace("_", " ")}</Pill>{a.lead && <span className="muted">to {a.lead}</span>}</div>
            <h3 style={{ fontSize: 16, margin: "8px 0 0" }}>{a.subject}</h3>
            {a.body && <pre>{a.body}</pre>}
            {a.flags.map((fl: string, i: number) => <div key={i} className={"flag" + (fl.startsWith("BLOCK") ? " b" : "")}>{fl}</div>)}
            <div style={{ display: "flex", gap: 8, marginTop: 10 }}><button className="btn primary sm" onClick={() => go(a.id, "approve")}>Approve</button><button className="btn sm bad" onClick={() => go(a.id, "reject")}>Reject</button></div>
          </div>))}
        {rows && !rows.length && <div className="card panel"><h3>All clear</h3><p className="muted">Nothing is waiting for you. Run an agent from the Agents tab to see its drafts here.</p></div>}
      </div>
    </>
  );
}

function Ads({ d }: { d: any }) {
  const [rows, setRows] = useState<any[] | null>(null);
  useEffect(() => { api("/api/campaigns").then(setRows); }, []);
  const pct = d ? Math.min(100, (d.ads.daily_budget_cents / d.ads.cap_cents) * 100) : 0;
  return (
    <>
      <Head t="Ads" s="Proposals come from what people actually search. Launching always needs your approval." />
      {d && <div className="card panel" style={{ margin: "16px 0" }}><div style={{ display: "flex", justifyContent: "space-between" }}><b>Daily budget in use</b><span>{usd(d.ads.daily_budget_cents)} of {usd(d.ads.cap_cents)} cap</span></div>
        <div style={{ height: 10, borderRadius: 99, background: "var(--surface-2)", marginTop: 8, overflow: "hidden" }}><div style={{ width: pct + "%", height: "100%", background: "linear-gradient(90deg,var(--brand),var(--heart))" }} /></div></div>}
      <div className="card scroll"><table><thead><tr><th>Campaign</th><th>Status</th><th>Daily</th><th>Spend</th><th>Leads</th><th>Cost / lead</th><th>Keywords</th></tr></thead>
        <tbody>{rows?.map(c => <tr key={c.id}><td><b>{c.name}</b></td><td><Pill tone={c.status === "live" ? "ok" : c.status === "paused" ? "bad" : "warn"}>{c.status}</Pill></td><td>{usd(c.daily_budget_cents)}</td><td>{usd(c.spend_cents)}</td><td>{c.leads}</td><td>{usd(c.cpl_cents)}</td><td className="muted" style={{ maxWidth: 280 }}>{c.keywords.join(", ")}</td></tr>)}</tbody></table>
        {rows && !rows.length && <p className="muted" style={{ padding: 20 }}>No campaigns yet. Run the Ads agent to propose some.</p>}</div>
    </>
  );
}

function Billing({ say, refresh }: { say: (m: string) => void; refresh: () => void }) {
  const [rows, setRows] = useState<any[] | null>(null); const [f, setF] = useState({ customer: "", email: "", description: "", amount: "", terms_days: 30 });
  const load = () => api("/api/invoices").then(setRows); useEffect(() => { load(); }, []);
  const add = async (e: React.FormEvent) => { e.preventDefault(); try { await api("/api/invoices", { method: "POST", body: { ...f, amount: parseFloat(f.amount) } }); say("Invoice drafted. Approve it in Approvals to send."); setF({ customer: "", email: "", description: "", amount: "", terms_days: 30 }); load(); refresh(); } catch (x: any) { say(x.message); } };
  const paid = async (id: number) => { await api(`/api/invoices/${id}/paid`, { method: "POST" }); say("Marked paid; queued reminders cancelled"); load(); refresh(); };
  return (
    <>
      <Head t="Billing" s="Reminders go out 3 days before, on the due date, then at 3, 7 and 14 days late. At 14 and 30 days a person is asked to step in." />
      <form className="card panel" onSubmit={add} style={{ margin: "16px 0", display: "grid", gridTemplateColumns: "repeat(auto-fit,minmax(150px,1fr))", gap: 10, alignItems: "end" }}>
        <div><label>Customer</label><input value={f.customer} onChange={e => setF({ ...f, customer: e.target.value })} required /></div>
        <div><label>Billing email</label><input type="email" value={f.email} onChange={e => setF({ ...f, email: e.target.value })} required /></div>
        <div><label>Description</label><input value={f.description} onChange={e => setF({ ...f, description: e.target.value })} /></div>
        <div><label>Amount (USD)</label><input type="number" min="1" step="0.01" value={f.amount} onChange={e => setF({ ...f, amount: e.target.value })} required /></div>
        <div><label>Terms (days)</label><input type="number" min="0" value={f.terms_days} onChange={e => setF({ ...f, terms_days: +e.target.value })} /></div>
        <button className="btn blue">Create invoice</button>
      </form>
      <div className="card scroll"><table><thead><tr><th>Invoice</th><th>Customer</th><th>Amount</th><th>Due</th><th>Status</th><th /></tr></thead>
        <tbody>{rows?.map(i => <tr key={i.id}><td><b>{i.number}</b><div className="muted" style={{ fontSize: 13 }}>{i.description}</div></td><td>{i.customer}</td><td>{usd(i.amount_cents)}</td><td>{i.due}</td>
          <td><Pill tone={i.status === "paid" ? "ok" : i.overdue_days ? "bad" : i.status === "sent" ? "bl" : ""}>{i.overdue_days ? `${i.overdue_days}d overdue` : i.status}</Pill>{i.escalated && <> <Pill tone="warn">escalated</Pill></>}</td>
          <td style={{ textAlign: "right" }}>{i.status === "sent" && <button className="btn sm" onClick={() => paid(i.id)}>Mark paid</button>}</td></tr>)}</tbody></table>
        {rows && !rows.length && <p className="muted" style={{ padding: 20 }}>No invoices yet.</p>}</div>
    </>
  );
}

const AGENT_INFO: Record<string, [string, string]> = {
  lead: ["Lead finder", "Scores every lead and keeps the score fresh."], outreach: ["Outreach", "Drafts first emails and follow-ups, checks claims and consent."],
  ads: ["Ads", "Proposes campaigns from search demand, pauses waste. Launch always needs a person."], closer: ["Closer", "Sets the next best action and flags stalled deals."], billing: ["Billing", "Sends invoices and chases payment on a fixed ladder."],
};
function Agents({ say, refresh }: { say: (m: string) => void; refresh: () => void }) {
  const [rows, setRows] = useState<any[] | null>(null); const [busy, setBusy] = useState("");
  const load = () => api("/api/agents").then(setRows); useEffect(() => { load(); }, []);
  const mode = async (n: string, m: string) => { await api(`/api/agents/${n}`, { method: "PATCH", body: { mode: m } }); load(); say(`${AGENT_INFO[n][0]}: ${m}`); };
  const run = async (n: string) => { setBusy(n); try { const r = await api(`/api/agents/${n}/run`, { method: "POST" }); say(`${AGENT_INFO[n][0]}: ${r.summary}`); } finally { setBusy(""); load(); refresh(); } };
  return (
    <>
      <Head t="Agents" s="They run on their own every few minutes on the worker. Off: stopped. Approve: drafts wait for you. Auto: acts alone, still inside the guardrails." />
      <div className="two" style={{ marginTop: 16 }}>
        {rows?.map(a => (
          <div key={a.name} className="card panel">
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}><h3 style={{ margin: 0 }}>{AGENT_INFO[a.name][0]}</h3>
              <div className="seg" role="group" aria-label="Mode">{["off", "approve", "auto"].map(m => <button key={m} className={a.mode === m ? "on" : ""} onClick={() => mode(a.name, m)}>{m}</button>)}</div></div>
            <p className="muted">{AGENT_INFO[a.name][1]}</p>
            <div className="muted" style={{ fontSize: 13 }}>Last run: {a.last_run ? new Date(a.last_run + "Z").toLocaleString() : "never"}{a.last_summary && <> · {a.last_summary}</>}</div>
            <button className="btn sm" style={{ marginTop: 10 }} disabled={a.mode === "off" || busy === a.name} onClick={() => run(a.name)}>{busy === a.name ? "Running…" : "Run now"}</button>
          </div>))}
      </div>
    </>
  );
}

function Audit() {
  const [rows, setRows] = useState<any[] | null>(null); useEffect(() => { api("/api/audit").then(setRows); }, []);
  return <><Head t="Audit log" s="Every queued, approved, sent and changed thing, newest first." /><div className="card scroll" style={{ marginTop: 16 }}><table><thead><tr><th>When</th><th>Who</th><th>Event</th><th>Detail</th></tr></thead>
    <tbody>{rows?.map((a, i) => <tr key={i}><td className="muted" style={{ whiteSpace: "nowrap" }}>{new Date(a.at + "Z").toLocaleString()}</td><td>{a.actor}</td><td><Pill>{a.event}</Pill></td><td className="muted">{a.detail}</td></tr>)}</tbody></table></div></>;
}

function Palette({ onClose }: { onClose: () => void }) {
  const [q, setQ] = useState(""); const [res, setRes] = useState<any[]>([]); const ref = useRef<HTMLInputElement>(null);
  useEffect(() => { ref.current?.focus(); }, []);
  useEffect(() => { const t = setTimeout(() => { q.trim() ? api(`/api/admin/search?q=${encodeURIComponent(q)}`).then(r => setRes(r.results)).catch(() => {}) : setRes([]); }, 150); return () => clearTimeout(t); }, [q]);
  const go = (r: any) => { onClose(); location.hash = r.type === "lead" ? "#/admin/leads" : r.type === "invoice" ? "#/admin/billing" : r.type === "campaign" ? "#/admin/ads" : "#/"; };
  return (
    <div className="cmdk" onMouseDown={onClose}><div className="card box" onMouseDown={e => e.stopPropagation()}>
      <input ref={ref} value={q} onChange={e => setQ(e.target.value)} placeholder="Search leads, invoices, campaigns, products…" aria-label="Search everything" />
      <div style={{ maxHeight: 360, overflow: "auto", marginTop: 8 }}>{res.map(r => <button key={r.id} className="nav" style={{ width: "100%" }} onClick={() => go(r)}><Pill tone="bl">{r.type}</Pill><span style={{ color: "var(--text)" }}><Hl text={r.title} q={q} /></span></button>)}
        {q && !res.length && <p className="muted" style={{ padding: 10 }}>Nothing found.</p>}</div></div></div>
  );
}
