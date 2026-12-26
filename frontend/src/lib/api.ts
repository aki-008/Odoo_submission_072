const B = (import.meta as any).env?.VITE_API_URL ?? '';
async function req(path: string, init?: RequestInit) {
  const token = localStorage.getItem('dharti_token') ?? sessionStorage.getItem('dharti_token');
  const headers: Record<string, string> = { 'Content-Type': 'application/json', ...(token ? { Authorization: `Bearer ${token}` } : {}) };
  const r = await fetch(`${B}${path}`, { ...init, headers });
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error((data as any).detail || `Request failed (${r.status})`);
  return data;
}
export const api = {
  get: (p: string) => req(p),
  post: (p: string, body: unknown = {}) =>
    req(p, { method: 'POST', body: JSON.stringify(body) }),
};
export const inr = (n: number) => '₹' + Number(n || 0).toLocaleString('en-IN');
