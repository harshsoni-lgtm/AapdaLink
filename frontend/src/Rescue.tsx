import { FormEvent, useEffect, useState } from "react";
import { api, Incident, Session } from "./api";

type Team = { id: number; name: string; contact: string; available: boolean };
type Op = { id: number; status: string; next: string | null; team: string; incident_id: number; category: string;
  description: string; village: string; district: string; lat: number; lon: number };
const words = (s: string) => s.replace(/_/g, " ");

export default function Rescue({ session, incidents, refresh }: { session: Session; incidents: Incident[]; refresh: () => void }) {
  const officer = ["admin", "officer"].includes(session.role);
  const [teams, setTeams] = useState<Team[]>([]);
  const [ops, setOps] = useState<Op[]>([]);
  const [error, setError] = useState("");
  const token = session.access_token;
  const load = () => Promise.all([
    api<Op[]>("/rescue/operations", undefined, token).then(setOps),
    officer ? api<Team[]>("/rescue/teams", undefined, token).then(setTeams) : null,
  ]).catch((e) => setError(e.message));
  useEffect(() => {
    load();
    const timer = setInterval(load, 15000);
    return () => clearInterval(timer);
  }, []);
  const send = (path: string, body: unknown) =>
    api(path, body, token).then(() => { setError(""); load(); refresh(); return true; }).catch((e) => { setError(e.message); return false; });

  async function submit(e: FormEvent<HTMLFormElement>, path: string) {
    e.preventDefault();
    const form = e.currentTarget;
    const f = Object.fromEntries(new FormData(form));
    const body = path === "/rescue/assign" ? { incident_id: Number(f.incident_id), team_id: Number(f.team_id) } : f;
    if (await send(path, body)) form.reset();
  }

  return (
    <div className="card space-y-3">
      <h2 className="text-lg font-semibold">Rescue operations</h2>
      {error && <p role="alert" className="text-red-500">{error}</p>}
      {ops.length === 0 && <p className="muted">No operations yet.</p>}
      {ops.map((o) => (
        <div key={o.id} className="border-t border-(--line) pt-2">
          <b>{o.team}</b> → #{o.incident_id} {words(o.category)} · <span className="capitalize">{words(o.status)}</span>
          <p className="muted">{o.description} · {o.village}, {o.district} ·{" "}
            <a className="underline" target="_blank" rel="noreferrer" href={`https://www.openstreetmap.org/?mlat=${o.lat}&mlon=${o.lon}#map=15/${o.lat}/${o.lon}`}>View location</a></p>
          {o.next && <button className="btn ghost mt-1" onClick={() => send(`/rescue/assignments/${o.id}/advance`, {})}>Mark {words(o.next)}</button>}
        </div>
      ))}
      {officer && (
        <>
          <form onSubmit={(e) => submit(e, "/rescue/assign")} className="grid gap-2 border-t border-(--line) pt-3 md:grid-cols-3">
            <select className="field" name="incident_id" aria-label="Verified incident" required>
              <option value="">Verified incident…</option>
              {incidents.filter((i) => i.status === "verified").map((i) => <option key={i.id} value={i.id}>#{i.id} {words(i.category)}, {i.village}</option>)}
            </select>
            <select className="field" name="team_id" aria-label="Team" required>
              <option value="">Available team…</option>
              {teams.filter((t) => t.available).map((t) => <option key={t.id} value={t.id}>{t.name}</option>)}
            </select>
            <button className="btn">Assign</button>
          </form>
          <form onSubmit={(e) => submit(e, "/rescue/teams")} className="grid gap-2 md:grid-cols-4">
            <input className="field" name="name" placeholder="New team name" required />
            <input className="field" name="leader_email" type="email" placeholder="Rescue account email" required />
            <input className="field" name="contact" placeholder="Contact" />
            <button className="btn ghost">Add team</button>
          </form>
        </>
      )}
    </div>
  );
}
