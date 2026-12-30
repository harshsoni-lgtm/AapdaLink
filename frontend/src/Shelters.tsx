import { FormEvent, useEffect, useState } from "react";
import { api, Session, Shelter } from "./api";

type Props = { session: Session; origin: { lat: string; lon: string }; items: Shelter[]; setItems: (s: Shelter[]) => void };

function km(a: number, b: number, c: number, d: number) {
  const r = Math.PI / 180;
  const h = Math.sin((c - a) * r / 2) ** 2 + Math.cos(a * r) * Math.cos(c * r) * Math.sin((d - b) * r / 2) ** 2;
  return 12742 * Math.asin(Math.sqrt(h));
}

export default function Shelters({ session, origin, items, setItems }: Props) {
  const staff = ["admin", "officer", "field"].includes(session.role);
  const [error, setError] = useState("");
  const token = session.access_token;
  const load = () => api<Shelter[]>("/evacuation/shelters", undefined, token).then((s) => { setItems(s); setError(""); }).catch((e) => setError(e.message));
  useEffect(() => { load(); }, []);
  const has = origin.lat !== "" && origin.lon !== "";
  const dist = (s: Shelter) => km(+origin.lat, +origin.lon, s.lat, s.lon);
  const sorted = has ? [...items].sort((a, b) => Number(a.occupancy >= a.capacity) - Number(b.occupancy >= b.capacity) || dist(a) - dist(b)) : items;

  async function add(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = e.currentTarget;
    const f = Object.fromEntries(new FormData(form));
    try {
      await api("/evacuation/shelters", { ...f, capacity: Number(f.capacity), lat: Number(origin.lat), lon: Number(origin.lon) }, token);
      form.reset(); await load();
    } catch (err) { setError((err as Error).message); }
  }
  const update = (s: Shelter) => {
    const value = prompt(`People now at ${s.name} (capacity ${s.capacity})`, String(s.occupancy));
    if (value?.trim()) api(`/evacuation/shelters/${s.id}/occupancy`, { occupancy: Number(value) }, token).then(load).catch((e) => setError(e.message));
  };

  return (
    <div className="card space-y-3">
      <h2 className="text-lg font-semibold">Shelters</h2>
      <p className="muted">{has ? "Nearest with space first. Straight-line distance, not a road route or a safety check." : "Click the map or use your location to sort by distance."}</p>
      {error && <p role="alert" className="text-red-500">{error}</p>}
      {items.length === 0 && <p className="muted">No shelters added yet.</p>}
      {sorted.map((s) => (
        <div key={s.id} className="flex flex-wrap items-center justify-between gap-2 border-t border-(--line) pt-2">
          <div>
            <b>{s.name}</b>{has && <span className="muted"> · {dist(s).toFixed(1)} km</span>}
            <p className="muted">{s.occupancy >= s.capacity ? "Full" : `${s.capacity - s.occupancy} of ${s.capacity} places free`}
              {s.contact && ` · ${s.contact}`} · updated {new Date(s.updated_at + "Z").toLocaleString()}</p>
          </div>
          {staff && <button className="btn ghost" onClick={() => update(s)}>Update occupancy</button>}
        </div>
      ))}
      {staff && (
        <form onSubmit={add} className="grid gap-2 border-t border-(--line) pt-3 md:grid-cols-3">
          <input className="field" name="name" placeholder="Shelter name" required />
          <input className="field" name="contact" placeholder="Contact" />
          <input className="field" name="capacity" type="number" min={1} placeholder="Capacity" required />
          <button className="btn md:col-span-3" disabled={!has}>{has ? "Add shelter at selected point" : "Select a point on the map to add a shelter"}</button>
        </form>
      )}
    </div>
  );
}
