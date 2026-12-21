import { useEffect, useState } from "react";
import { api, getToken, setToken } from "./api";
import { Brand, ThemeToggle } from "./ui";
import Public from "./Public";
import Admin from "./Admin";

const useHash = () => { const [h, setH] = useState(location.hash || "#/"); useEffect(() => { const f = () => setH(location.hash || "#/"); addEventListener("hashchange", f); return () => removeEventListener("hashchange", f); }, []); return h; };

function Login() {
  const [email, setEmail] = useState(""); const [pw, setPw] = useState(""); const [err, setErr] = useState("");
  const go = async (e: React.FormEvent) => { e.preventDefault(); setErr(""); try { const r = await api("/api/auth/login", { method: "POST", body: { email, password: pw } }); setToken(r.token); location.hash = "#/admin/overview"; } catch (x: any) { setErr(x.message); } };
  return (
    <form className="card login" onSubmit={go}>
      <Brand sub="Growth" /><h2 style={{ margin: "18px 0 14px", fontSize: 22 }}>Team sign in</h2>
      <label htmlFor="em">Email</label><input id="em" type="email" value={email} onChange={e => setEmail(e.target.value)} required autoFocus />
      <label htmlFor="pw" style={{ marginTop: 10 }}>Password</label><input id="pw" type="password" value={pw} onChange={e => setPw(e.target.value)} required />
      {err && <p className="flag b">{err}</p>}
      <button className="btn primary" style={{ width: "100%", marginTop: 16 }}>Sign in</button>
    </form>
  );
}

export default function App() {
  const h = useHash();
  if (h.startsWith("#/admin")) {
    if (!getToken()) { location.hash = "#/login"; return null; }
    return <Admin tab={h.split("/")[2] || "overview"} />;
  }
  if (h.startsWith("#/login")) return <><header className="top"><Brand /><div className="spacer" /><ThemeToggle /></header><Login /></>;
  return (
    <>
      <header className="top"><Brand sub="Search" /><div className="spacer" />
        <button className="btn ghost" onClick={() => (location.hash = getToken() ? "#/admin/overview" : "#/login")}>Team sign in</button><ThemeToggle /></header>
      <Public />
    </>
  );
}
