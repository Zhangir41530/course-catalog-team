import { apiBase } from "@/lib/config";
import { sameOrigin } from "@/lib/origin";
import { problem } from "@/lib/route-problem";
import { readSession } from "@/lib/session";

// RT-02: the browser never sees the JWT, so it asks here for a one-time ticket
// (30 seconds, single use) and puts only the ticket in the WebSocket address.
export async function POST(request: Request) {
  if (!sameOrigin(request)) return problem(403, "forbidden", "Requests from other sites are not accepted");
  const token = await readSession();
  if (!token) return problem(401, "unauthorized", "Sign-in is required");
  const headers = { Authorization: `Bearer ${token}` };
  let res: Response;
  try {
    res = await fetch(`${apiBase()}/ws/ticket`, { method: "POST", headers, cache: "no-store" });
  } catch {
    return problem(503, "service-unavailable", "The service is not answering, try again");
  }
  return new Response(res.body, {
    status: res.status,
    headers: { "Content-Type": res.headers.get("content-type") ?? "application/json", "Cache-Control": "no-store" },
  });
}
