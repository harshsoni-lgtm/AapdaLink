import { FormEvent, useEffect, useState } from "react";
import { api, Incident, Session, Shelter } from "./api";
import MapView from "./MapView";
import Alerts from "./Alerts";
import Shelters from "./Shelters";
import Rescue from "./Rescue";
import Landing from "./Landing";

type Risk = Record<number, { level: string; score: number; reasons: string[] }>;

const CATEGORIES = ["landslide","slope_crack","soil_movement","flood","road_block","rockfall","heavy_rain","infrastructure","missing_person","other"];
const SEVERITY = ["Low","Moderate","High","Critical"];
const COLORS = ["#16803c","#b7791f","#d9560b","#c81e1e"];
const label = (s: string) => s.replace(/_/g, " ").replace(/^./, (c) => c.toUpperCase());

function ThemePicker() {
  const [theme, setTheme] = useState(localStorage.getItem("theme") || "system");
  useEffect(() => {
    const mq = matchMedia("(prefers-color-scheme: dark)");
    const apply = () => document.documentElement.classList.toggle("dark", theme === "dark" || (theme === "system" && mq.matches));
    localStorage.setItem("theme", theme);
    apply();
    mq.addEventListener("change", apply);
    return () => mq.removeEventListener("change", apply);
  }, [theme]);
  return (
    <select aria-label="Theme" className="field !w-auto" value={theme} onChange={(e) => setTheme(e.target.value)}>
      <option value="light">Light</option><option value="dark">Dark</option><option value="system">System</option>
    </select>
  );
}

function Login({ onLogin }: { onLogin: (s: Session) => void }) {
  const [isNew, setNew] = useState(false);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const creds = Object.fromEntries(new FormData(e.currentTarget));
    setBusy(true); setError("");
    try {
      if (isNew) await api("/auth/register", creds);
      onLogin(await api<Session>("/auth/login", creds));
    } catch (err) { setError((err as Error).message); }
    setBusy(false);
  }
  return (
    <form onSubmit={submit} className="card mx-auto mt-10 max-w-sm space-y-3">
      <h2 className="text-xl font-semibold">{isNew ? "Create community account" : "Sign in"}</h2>
      <input className="field" name="email" type="email" placeholder="Email" required />
      <input className="field" name="password" type="password" placeholder="Password (8+ characters)" minLength={8} required />
      {error && <p role="alert" className="text-red-500">{error}</p>}
      <button className="btn w-full" disabled={busy}>{isNew ? "Register" : "Sign in"}</button>
      <button type="button" className="muted underline" onClick={() => setNew(!isNew)}>
        {isNew ? "I already have an account" : "Create an account"}
      </button>
    </form>
  );
}

function Dashboard({ session }: { session: Session }) {
  const staff = ["admin", "officer", "field"].includes(session.role);
  const [items, setItems] = useState<Incident[] | null>(null);
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const [pos, setPos] = useState({ lat: "", lon: "" });
  const [clientId, setClientId] = useState(() => crypto.randomUUID());
  const [shelters, setShelters] = useState<Shelter[]>([]);
  const [risk, setRisk] = useState<Risk>({});
  const loadRisk = () => { if (staff) api<Risk>("/risk/assessments", undefined, session.access_token).then(setRisk).catch((e) => setMessage(e.message)); };
  const load = () => api<Incident[]>("/incidents", undefined, session.access_token).then(setItems).catch((e) => setMessage(e.message));
  useEffect(() => { load(); loadRisk(); }, []);

  async function report(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = e.currentTarget;
    const f = Object.fromEntries(new FormData(form));
    setBusy(true); setMessage("");
    try {
      await api("/incidents", { ...f, client_id: clientId, lat: Number(pos.lat), lon: Number(pos.lon), severity: Number(f.severity) }, session.access_token);
      form.reset(); setPos({ lat: "", lon: "" }); setClientId(crypto.randomUUID());
      setMessage("Report received by the server.");
      await load(); loadRisk();
    } catch (err) { setMessage((err as Error).message); }
    setBusy(false);
  }
  const locate = () => navigator.geolocation.getCurrentPosition(
    (p) => setPos({ lat: p.coords.latitude.toFixed(5), lon: p.coords.longitude.toFixed(5) }),
    () => setMessage("Could not get your location. Enter it manually."));
  const decide = (id: number, status: string) =>
    api(`/incidents/${id}/verify`, { status }, session.access_token).then(() => { load(); loadRisk(); }).catch((e) => setMessage(e.message));

  return (
    <div className="grid gap-6 lg:grid-cols-[380px_1fr]">
      <form onSubmit={report} className="card space-y-3 self-start">
        <h2 className="text-lg font-semibold">Report an incident</h2>
        <select className="field" name="category" aria-label="Category">{CATEGORIES.map((c) => <option key={c} value={c}>{label(c)}</option>)}</select>
        <textarea className="field" name="description" placeholder="What happened?" minLength={5} required />
        <input className="field" name="village" placeholder="Village" required />
        <input className="field" name="district" placeholder="District" required />
        <div className="flex gap-2">
          {(["lat", "lon"] as const).map((k) => (
            <input key={k} className="field" type="number" step="any" placeholder={k === "lat" ? "Latitude" : "Longitude"} required
              value={pos[k]} onChange={(e) => setPos({ ...pos, [k]: e.target.value })} />
          ))}
        </div>
        <button type="button" className="btn ghost w-full" onClick={locate}>Use my location</button>
        <select className="field" name="severity" aria-label="Severity">{SEVERITY.map((s, i) => <option key={s} value={i + 1}>{s} severity</option>)}</select>
        <button className="btn w-full" disabled={busy}>{busy ? "Sending…" : "Submit report"}</button>
        {message && <p role="status" className="muted">{message}</p>}
      </form>

      <section className="space-y-3">
        <h2 className="text-lg font-semibold">{staff ? "Incoming reports" : "My reports"}</h2>
        <MapView shelters={shelters} items={items ?? []} colors={COLORS} picked={pos} onPick={(lat, lon) => setPos({ lat, lon })} />
        <p className="muted">Click the map to set the report location. Circles are reports, coloured by severity. Squares are shelters.</p>
        {["admin", "officer", "rescue"].includes(session.role) && <Rescue session={session} incidents={items ?? []} refresh={load} />}
        <Shelters session={session} origin={pos} items={shelters} setItems={setShelters} />
        {items === null && <p className="muted">Loading…</p>}
        {items?.length === 0 && <p className="card muted">No reports yet.</p>}
        {items?.map((i) => (
          <article key={i.id} className="card" style={{ borderLeft: `4px solid ${COLORS[i.severity - 1]}` }}>
            <div className="flex justify-between gap-3">
              <h3 className="font-semibold">#{i.id} {label(i.category)} · {SEVERITY[i.severity - 1]}</h3>
              <span className="muted">{label(i.status)}</span>
            </div>
            <p className="my-1">{i.description}</p>
            <p className="muted">{i.village}, {i.district} · {i.lat}, {i.lon} · {new Date(i.created_at + "Z").toLocaleString()}</p>
            {risk[i.id] && (
              <details className="muted"><summary>Priority: <b>{risk[i.id].level}</b> ({risk[i.id].score}/100, rule-based, not a prediction)</summary>
                {risk[i.id].reasons.map((r) => <div key={r}>{r}</div>)}</details>
            )}
            {i.duplicate_of && <p className="muted">Possible duplicate of #{i.duplicate_of}</p>}
            {staff && ["pending", "under_review"].includes(i.status) && (
              <div className="mt-3 flex gap-2">
                <button className="btn" onClick={() => decide(i.id, "verified")}>Verify</button>
                <button className="btn ghost" onClick={() => decide(i.id, "rejected")}>Reject</button>
              </div>
            )}
          </article>
        ))}
      </section>
    </div>
  );
}

export default function App() {
  const [session, setSession] = useState<Session | null>(() => JSON.parse(sessionStorage.getItem("session") || "null"));
  const [start, setStart] = useState(false);
  const save = (s: Session | null) => { s ? sessionStorage.setItem("session", JSON.stringify(s)) : sessionStorage.clear(); setSession(s); };
  return (
    <>
      <header className="flex flex-wrap items-center justify-between gap-3 border-b border-(--line) bg-(--card) px-5 py-3">
        <div><h1 className="text-xl font-bold">AapdaLink</h1><p className="muted">Demonstration build. Not an official warning system.</p></div>
        <div className="flex gap-2">
          <ThemePicker />
          {session && <button className="btn ghost" onClick={() => save(null)}>Sign out ({session.role})</button>}
        </div>
      </header>
      <main className="mx-auto max-w-6xl p-5">{session ? <><Alerts session={session} /><Dashboard session={session} /></> : start ? <Login onLogin={save} /> : <Landing onStart={() => setStart(true)} />}</main>
    </>
  );
}
