import { FormEvent, useEffect, useState } from "react";
import { api, Session } from "./api";

type Alert = { id: number; district: string; level: string; title_en: string; message_en: string; title_hi: string;
  message_hi: string; expires_at: string; acknowledged: boolean; ack_count?: number };
const LEVELS = { information: "#2563eb", advisory: "#b7791f", warning: "#d9560b", severe: "#c81e1e", evacuate: "#8b0000" };

export default function Alerts({ session }: { session: Session }) {
  const staff = ["admin", "officer", "field"].includes(session.role);
  const canCreate = ["admin", "officer"].includes(session.role);
  const [items, setItems] = useState<Alert[]>([]);
  const [district, setDistrict] = useState(localStorage.getItem("district") || "");
  const [hindi, setHindi] = useState(false);
  const [error, setError] = useState("");
  const token = session.access_token;
  const load = () => api<Alert[]>(`/alerts?district=${encodeURIComponent(district)}`, undefined, token)
    .then((a) => { setItems(a); setError(""); }).catch((e) => setError(e.message));
  useEffect(() => {
    localStorage.setItem("district", district);
    load();
    const timer = setInterval(load, 30000);
    return () => clearInterval(timer);
  }, [district]);

  async function publish(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = e.currentTarget;
    const f = Object.fromEntries(new FormData(form));
    if (!confirm(`Publish this alert for ${f.district}?`)) return;
    try {
      await api("/alerts", { ...f, hours_valid: Number(f.hours_valid) }, token);
      form.reset(); await load();
    } catch (err) { setError((err as Error).message); }
  }

  return (
    <section className="mb-6 space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-lg font-semibold">Active alerts <span className="muted">(in-app only, no SMS is sent)</span></h2>
        <div className="flex gap-2">
          {!staff && <input className="field !w-48" placeholder="Your district" aria-label="Your district" value={district} onChange={(e) => setDistrict(e.target.value)} />}
          <button className="btn ghost" onClick={() => setHindi(!hindi)}>{hindi ? "English" : "हिन्दी"}</button>
        </div>
      </div>
      {error && <p role="alert" className="text-red-500">{error}</p>}
      {items.length === 0 && <p className="card muted">{!staff && !district ? "Enter your district to see its alerts." : "No active alerts."}</p>}
      {items.map((a) => (
        <article key={a.id} className="card" style={{ borderLeft: `6px solid ${LEVELS[a.level as keyof typeof LEVELS]}` }}>
          <p className="muted uppercase">{a.level} · {a.district} · until {new Date(a.expires_at + "Z").toLocaleString()}</p>
          <h3 className="font-semibold">{(hindi && a.title_hi) || a.title_en}</h3>
          <p className="mb-2">{(hindi && a.message_hi) || a.message_en}</p>
          <button className="btn ghost" disabled={a.acknowledged}
            onClick={() => api(`/alerts/${a.id}/acknowledge`, {}, token).then(load).catch((e) => setError(e.message))}>
            {a.acknowledged ? "Acknowledged ✓" : "Acknowledge"}
          </button>
          {a.ack_count !== undefined && <span className="muted ml-3">{a.ack_count} acknowledged</span>}
        </article>
      ))}
      {canCreate && (
        <details className="card">
          <summary className="cursor-pointer font-semibold">Create alert</summary>
          <form onSubmit={publish} className="mt-3 grid gap-3 md:grid-cols-2">
            <input className="field" name="district" placeholder="District" required />
            <div className="flex gap-2">
              <select className="field" name="level" aria-label="Level">{Object.keys(LEVELS).map((l) => <option key={l}>{l}</option>)}</select>
              <input className="field" name="hours_valid" type="number" min={1} max={168} defaultValue={6} aria-label="Valid for hours" />
            </div>
            <input className="field" name="title_en" placeholder="Title (English)" minLength={3} required />
            <input className="field" name="title_hi" placeholder="Title (Hindi, optional)" />
            <textarea className="field" name="message_en" placeholder="Warning and safety instructions (English)" minLength={5} required />
            <textarea className="field" name="message_hi" placeholder="Hindi (optional, have it checked)" />
            <button className="btn md:col-span-2">Publish alert</button>
          </form>
        </details>
      )}
    </section>
  );
}
