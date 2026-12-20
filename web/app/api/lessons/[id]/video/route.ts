import type { NextRequest } from "next/server";
import { apiBase } from "@/lib/config";
import { sameOrigin } from "@/lib/origin";
import { problem } from "@/lib/route-problem";
import { readSession } from "@/lib/session";

// The browser uploads the file here, at the site's own address; this handler
// adds the Bearer token from the httpOnly cookie and passes the body on to the
// API as a stream (VID-03, VID-06). The file never sits in memory as a whole,
// and the JWT never reaches the browser. proxy.ts does not run on /api/*.

export async function PUT(request: NextRequest, ctx: { params: Promise<{ id: string }> }) {
  // SEC-07: the cookie alone is not enough; the request must come from our own pages
  if (!sameOrigin(request)) return problem(403, "forbidden", "Requests from other sites are not accepted");
  const token = await readSession();
  if (!token) return problem(401, "unauthorized", "Sign-in is required");
  const { id } = await ctx.params;
  if (!/^\d+$/.test(id)) return problem(404, "lesson-not-found", "There is no such lesson");
  if (!request.body) return problem(415, "unsupported-video-type", "The request has no file");

  const headers: Record<string, string> = {
    Authorization: `Bearer ${token}`,
    "Content-Type": "application/octet-stream",
  };
  const length = request.headers.get("content-length");
  if (length) headers["Content-Length"] = length;

  let res: Response;
  try {
    res = await fetch(`${apiBase()}/lessons/${id}/video`, {
      method: "PUT",
      headers,
      body: request.body,
      // @ts-expect-error: Node's fetch needs duplex for a streamed request body
      duplex: "half",
      cache: "no-store",
    });
  } catch {
    return problem(503, "service-unavailable", "The service is not answering, try again");
  }
  return new Response(res.body, {
    status: res.status,
    headers: { "Content-Type": res.headers.get("content-type") ?? "application/json" },
  });
}
