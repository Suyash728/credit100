export const API = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8787";

export type Envelope<T> = { success: boolean; data: T | null; error: string | null };

/** Fetch an envelope endpoint; resolves to `data`, throws with the server's error message otherwise. */
export async function api<T>(path: string, init?: RequestInit): Promise<T> {
  const headers = new Headers(init?.headers);
  const res = await fetch(`${API}${path}`, { ...init, headers });
  const body = (await res.json()) as Envelope<T>;
  if (!body.success || body.data === null) throw new Error(body.error ?? `HTTP ${res.status}`);
  return body.data;
}

export const postJson = (body: unknown): RequestInit => ({
  method: "POST",
  headers: { "content-type": "application/json" },
  body: JSON.stringify(body),
});

export async function apiForm<T>(path: string, formData: FormData): Promise<T> {
  const res = await fetch(`${API}${path}`, { method: "POST", body: formData });
  const body = (await res.json()) as Envelope<T>;
  if (!body.success || body.data === null) throw new Error(body.error ?? `HTTP ${res.status}`);
  return body.data;
}
