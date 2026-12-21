import { useEffect, useState, ReactNode } from "react";

export const Icon = ({ d, size = 18 }: { d: string; size?: number }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d={d} /></svg>
);
export const I = {
  search: "M11 19a8 8 0 1 0 0-16 8 8 0 0 0 0 16zM21 21l-4.3-4.3",
  sun: "M12 17a5 5 0 1 0 0-10 5 5 0 0 0 0 10zM12 1v2M12 21v2M4.2 4.2l1.4 1.4M18.4 18.4l1.4 1.4M1 12h2M21 12h2M4.2 19.8l1.4-1.4M18.4 5.6l1.4-1.4",
  moon: "M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z",
  home: "M3 11l9-8 9 8M5 10v10h5v-6h4v6h5V10",
  users: "M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2M9 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM23 21v-2a4 4 0 0 0-3-3.9M16 3.1a4 4 0 0 1 0 7.8",
  check: "M20 6L9 17l-5-5", ads: "M3 11v2a1 1 0 0 0 1 1h3l5 4V6L7 10H4a1 1 0 0 0-1 1zM16 8a5 5 0 0 1 0 8",
  card: "M2 5h20v14H2zM2 10h20", bot: "M12 8V4M8 4h8M5 8h14v10a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2zM9 13h.01M15 13h.01", log: "M4 6h16M4 12h16M4 18h10", out: "M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4M16 17l5-5-5-5M21 12H9",
};

export function ThemeToggle() {
  const [t, setT] = useState(() => document.documentElement.dataset.theme || "light");
  useEffect(() => { document.documentElement.dataset.theme = t; try { localStorage.setItem("theme", t); } catch {} }, [t]);
  return (
    <button className="icon-btn" aria-label={t === "dark" ? "Switch to light mode" : "Switch to dark mode"} title={t === "dark" ? "Light mode" : "Dark mode"} onClick={() => setT(t === "dark" ? "light" : "dark")}>
      <Icon d={t === "dark" ? I.sun : I.moon} />
    </button>
  );
}

export const Brand = ({ sub }: { sub?: string }) => (
  <a className="brand" href="#/" style={{ textDecoration: "none" }}><img src="/logo.png" alt="CardioAI" /><span>CardioAI{sub ? <span className="muted" style={{ fontWeight: 600 }}> {sub}</span> : null}</span></a>
);

export function Toast({ msg, onDone }: { msg: string; onDone: () => void }) {
  useEffect(() => { const t = setTimeout(onDone, 3200); return () => clearTimeout(t); }, [msg]);
  return <div className="card toast" role="status">{msg}</div>;
}

export const Pill = ({ children, tone = "" }: { children: ReactNode; tone?: string }) => <span className={"pill " + tone}>{children}</span>;

export function Hl({ text, q }: { text: string; q: string }) {
  const words = q.toLowerCase().split(/\s+/).filter(w => w.length > 2);
  if (!words.length) return <>{text}</>;
  const re = new RegExp("(" + words.map(w => w.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).join("|") + ")", "ig");
  return <>{text.split(re).map((p, i) => (i % 2 ? <mark key={i}>{p}</mark> : p))}</>;
}
