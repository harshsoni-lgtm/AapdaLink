export type Session = { access_token: string; role: string };
export type Incident = { id: number; category: string; description: string; village: string; district: string;
  lat: number; lon: number; severity: number; status: string; duplicate_of: number | null; created_at: string };

export async function api<T>(path: string, body?: unknown, token?: string): Promise<T> {
  const res = await fetch("/api" + path, {
    method: body ? "POST" : "GET",
    headers: { "Content-Type": "application/json", ...(token && { Authorization: `Bearer ${token}` }) },
    body: body ? JSON.stringify(body) : undefined,
  }).catch(() => { throw new Error("Cannot reach the server. Nothing was sent."); });
  const data = await res.json().catch(() => null);
  if (!res.ok) {
    if (res.status === 401 && token) { sessionStorage.clear(); location.reload(); }
    const d = data?.detail;
    throw new Error(Array.isArray(d) ? d.map((e) => `${e.loc.at(-1)}: ${e.msg}`).join(", ") : d ?? "Server error. Is the backend running?");
  }
  return data as T;
}
export type Shelter = { id: number; name: string; contact: string; lat: number; lon: number; capacity: number; occupancy: number; updated_at: string };
