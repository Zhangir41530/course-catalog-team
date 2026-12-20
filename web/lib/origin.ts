import "server-only";

// For Route Handlers that change data on the strength of the cookie (SEC-07).
// Server Actions do this check themselves (Next.js compares Origin with Host).
export function sameOrigin(request: Request): boolean {
  const origin = request.headers.get("origin");
  if (!origin) return false;
  const expected = process.env.FRONTEND_ORIGIN ?? new URL(request.url).origin;
  return origin === expected.replace(/\/$/, "");
}
