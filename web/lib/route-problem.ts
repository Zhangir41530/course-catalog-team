import "server-only";

// Problem Details answers from our own Route Handlers, in the same format as the API.
export function problem(status: number, code: string, detail: string): Response {
  return Response.json(
    { type: `https://example.com/problems/${code}`, title: code, status, detail },
    { status, headers: { "Content-Type": "application/problem+json" } },
  );
}
