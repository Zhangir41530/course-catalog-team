// Reads the exp claim WITHOUT checking the signature. Used only by proxy.ts for
// an early redirect; the API checks the signature on every request.
export function tokenExpired(token: string, nowSeconds = Date.now() / 1000): boolean {
  const payload = token.split(".")[1];
  if (!payload) return true;
  try {
    const json = JSON.parse(atob(payload.replace(/-/g, "+").replace(/_/g, "/"))) as { exp?: unknown };
    return typeof json.exp !== "number" || json.exp <= nowSeconds;
  } catch {
    return true;
  }
}
