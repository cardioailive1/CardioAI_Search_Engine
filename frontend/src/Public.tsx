import { useEffect, useRef, useState } from "react";
import { api } from "./api";
import { Icon, I, Hl, Pill } from "./ui";

type Res = { id: string; type: string; title: string; snippet: string; url: string; tags: string[]; extra: any };
type Out = { query: string; total: number; facets: Record<string, number>; results: Res[]; did_you_mean: string | null };
const EXAMPLES = ["ECG risk model", "payer claims", "women's heart disease", "wearable monitoring", "validation methods", "pilot guide"];
const LABEL: Record<string, string> = { product: "Product", "use-case": "Use case", resource: "Resource" };

export default function Public() {
  const [q, setQ] = useState(""); const [sug, setSug] = useState<string[]>([]); const [sel, setSel] = useState(-1);
  const [out, setOut] = useState<Out | null>(null); const [busy, setBusy] = useState(false); const [type, setType] = useState("");
  const [prods, setProds] = useState<any[]>([]); const [err, setErr] = useState("");
  const input = useRef<HTMLInputElement>(null); const seq = useRef(0);

  useEffect(() => { api("/api/products").then(setProds).catch(() => {}); }, []);
  useEffect(() => {
    const h = (e: KeyboardEvent) => { if (e.key === "/" && document.activeElement?.tagName !== "INPUT" && document.activeElement?.tagName !== "TEXTAREA") { e.preventDefault(); input.current?.focus(); } };
    addEventListener("keydown", h); return () => removeEventListener("keydown", h);
  }, []);

  const run = async (term: string, t = type) => {
    const s = ++seq.current; setSug([]); setErr("");
    if (!term.trim()) { setOut(null); return; }
    setBusy(true);
    try { const r = await api<Out>(`/api/search?q=${encodeURIComponent(term)}&types=${t}`); if (s === seq.current) setOut(r); }
    catch (e: any) { setErr(e.message); } finally { if (s === seq.current) setBusy(false); }
  };
  useEffect(() => {
    const t = setTimeout(async () => { if (q.trim().length > 1) { try { setSug((await api<{ suggestions: string[] }>(`/api/suggest?q=${encodeURIComponent(q)}`)).suggestions); setSel(-1); } catch {} } else setSug([]); }, 140);
    return () => clearTimeout(t);
  }, [q]);

  const key = (e: React.KeyboardEvent) => {
    if (e.key === "ArrowDown" && sug.length) { e.preventDefault(); setSel(s => (s + 1) % sug.length); }
    else if (e.key === "ArrowUp" && sug.length) { e.preventDefault(); setSel(s => (s <= 0 ? sug.length - 1 : s - 1)); }
    else if (e.key === "Enter") { const v = sel >= 0 ? sug[sel] : q; setQ(v); run(v); }
    else if (e.key === "Escape") setSug([]);
  };
  const first = out?.results.find(r => r.type === "product");

  return (
    <>
      <section className="hero">
        <h1>Find the right <em>cardiac AI</em> for your health system or plan</h1>
        <p>Search our models, platforms and validation methods. Every result states what stage it is really at.</p>
        <div className="searchbox">
          <span className="mag"><Icon d={I.search} size={20} /></span>
          <input ref={input} value={q} onChange={e => setQ(e.target.value)} onKeyDown={key} placeholder="Try “ECG risk”, “payer claims”, “remote monitoring”…" aria-label="Search CardioAI" role="combobox" aria-expanded={sug.length > 0} aria-controls="sug" autoComplete="off" />
          <span className="kbd" aria-hidden="true">/</span>
          {sug.length > 0 && <div id="sug" className="card suggest" role="listbox">{sug.map((s, i) => <button key={s} role="option" aria-selected={i === sel} onMouseDown={() => { setQ(s); run(s); }}>{s}</button>)}</div>}
        </div>
        <div className="chips">{EXAMPLES.map(x => <button key={x} className="chip" onClick={() => { setQ(x); run(x); }}>{x}</button>)}</div>
      </section>

      <div className="wrap">
        {err && <p className="flag b">{err}</p>}
        {busy && !out && <div className="results"><div className="skel" /><div className="skel" /><div className="skel" /></div>}
        {out ? (
          <div className="layout2">
            <div>
              <div style={{ display: "flex", gap: 8, alignItems: "center", flexWrap: "wrap", marginBottom: 12 }}>
                <span className="muted">{out.total} result{out.total === 1 ? "" : "s"}</span>
                {["", ...Object.keys(out.facets)].map(f => <button key={f} className={"chip" + (type === f ? " on" : "")} onClick={() => { setType(f); run(q, f); }}>{f ? `${LABEL[f] || f} ${out.facets[f]}` : "All"}</button>)}
              </div>
              {out.total === 0 && <div className="card panel"><h3>No exact match</h3><p className="muted">{out.did_you_mean ? <>Did you mean <a href="#/" onClick={e => { e.preventDefault(); setQ(out.did_you_mean!); run(out.did_you_mean!); }}>{out.did_you_mean}</a>? </> : null}Tell us what you are looking for and a person will reply.</p></div>}
              <div className="results">
                {out.results.map(r => (
                  <article key={r.id} className="card result">
                    <div style={{ display: "flex", gap: 8, alignItems: "center" }}><Pill tone="bl">{LABEL[r.type] || r.type}</Pill>{r.extra?.stage && <Pill tone="warn">{r.extra.stage}</Pill>}</div>
                    <h3><Hl text={r.title} q={q} /></h3>
                    <div className="snip"><Hl text={r.snippet} q={q} /></div>
                    {r.extra?.audience && <div className="muted" style={{ fontSize: 13, marginTop: 6 }}>For {r.extra.audience}</div>}
                  </article>
                ))}
              </div>
            </div>
            <LeadForm q={q} interest={first?.extra?.slug || ""} />
          </div>
        ) : (
          <>
            <h2 style={{ fontSize: 22, margin: "8px 0 14px" }}>Products</h2>
            <div className="grid3">
              {prods.map(p => (
                <button key={p.slug} className="card prod" onClick={() => { setQ(p.name); run(p.name); window.scrollTo({ top: 0, behavior: "smooth" }); }} style={{ font: "inherit", color: "inherit" }}>
                  <h3>{p.name}</h3><p>{p.tagline}</p><div><Pill tone="warn">{p.stage}</Pill></div>
                </button>
              ))}
            </div>
          </>
        )}
      </div>
    </>
  );
}

function LeadForm({ q, interest }: { q: string; interest: string }) {
  const [f, setF] = useState({ name: "", email: "", org: "", title: "", org_type: "health_system", message: "", consent: false, website: "" });
  const [state, setState] = useState<"idle" | "sending" | "done">("idle"); const [err, setErr] = useState("");
  const set = (k: string, v: any) => setF(p => ({ ...p, [k]: v }));
  const submit = async (e: React.FormEvent) => {
    e.preventDefault(); setErr(""); setState("sending");
    try { await api("/api/leads/capture", { method: "POST", body: { ...f, interest, query: q } }); setState("done"); }
    catch (x: any) { setErr(x.message); setState("idle"); }
  };
  if (state === "done") return <aside className="card cta"><h3>Thank you</h3><p className="muted">A member of our team will reply by email. You can unsubscribe from any message.</p></aside>;
  return (
    <aside className="card cta">
      <h3>Talk to our team</h3>
      <p className="muted" style={{ marginTop: 0 }}>Tell us what you are working on. No patient information, please.</p>
      <form onSubmit={submit}>
        <div className="row"><label htmlFor="n">Name</label><input id="n" value={f.name} onChange={e => set("name", e.target.value)} required /></div>
        <div className="row"><label htmlFor="e">Work email</label><input id="e" type="email" value={f.email} onChange={e => set("email", e.target.value)} required /></div>
        <div className="row"><label htmlFor="o">Organization</label><input id="o" value={f.org} onChange={e => set("org", e.target.value)} /></div>
        <div className="row"><label htmlFor="t">Role</label><input id="t" value={f.title} onChange={e => set("title", e.target.value)} placeholder="e.g. Chief Medical Officer" /></div>
        <div className="row"><label htmlFor="ot">Organization type</label>
          <select id="ot" value={f.org_type} onChange={e => set("org_type", e.target.value)}><option value="health_system">Health system</option><option value="payer">Payer or health plan</option><option value="digital_health">Digital health</option><option value="research">Research</option><option value="other">Other</option></select></div>
        <div className="row"><label htmlFor="m">What are you looking for?</label><textarea id="m" rows={3} value={f.message} onChange={e => set("message", e.target.value)} /></div>
        <input tabIndex={-1} autoComplete="off" aria-hidden="true" style={{ position: "absolute", left: -9999, width: 1 }} value={f.website} onChange={e => set("website", e.target.value)} />
        <label style={{ display: "flex", gap: 8, alignItems: "flex-start", fontWeight: 500, marginTop: 10 }}><input type="checkbox" style={{ width: 16, marginTop: 3 }} checked={f.consent} onChange={e => set("consent", e.target.checked)} />I agree to be contacted about CardioAI products.</label>
        {err && <p className="flag b">{err}</p>}
        <button className="btn primary" style={{ width: "100%", marginTop: 12 }} disabled={state === "sending"}>{state === "sending" ? "Sending…" : "Request a conversation"}</button>
      </form>
    </aside>
  );
}
