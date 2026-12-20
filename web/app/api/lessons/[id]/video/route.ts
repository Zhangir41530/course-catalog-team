import type { NextRequest } from "next/server";
import { apiBase } from "@/lib/config";
import { sameOrigin } from "@/lib/origin";
import { problem } from "@/lib/route-problem";
import { readSession } from "@/lib/session";

// The browser uploads the file here, at the site's own address; this handler
// adds the Bearer token from the httpOnly cookie and passes the body on to the
// API as a stream (VID-03, VID-06). The file never sits in memory as a whole,
// and the JWT never reaches the browser. proxy.ts does not run on /api/*.

// The player asks for the video here, at the page's own address (VID-04). The
// handler adds the token and passes Range through, so seeking works and the
// file is streamed piece by piece instead of being read into memory.
const PASS_HEADERS = ["content-type", "content-length", "content-range", "accept-ranges", "cache-control"];

export async function GET(request: NextRequest, ctx: { params: Promise<{ id: string }> }) {
  const token = await readSession();
  if (!token) return problem(401, "unauthorized", "Sign-in is required");
  const { id } = await ctx.params;
  if (!/^\d+$/.test(id)) return problem(404, "lesson-not-found", "There is no such lesson");

  const headers: Record<string, string> = { Authorization: `Bearer ${token}` };
  const range = request.headers.get("range");
  if (range) headers.Range = range;
  let res: Response;
  try {
    res = await fetch(`${apiBase()}/lessons/${id}/video`, { headers, cache: "no-store", signal: request.signal });
  } catch {
    return problem(503, "service-unavailable", "The service is not answering, try again");
  }
  const out = new Headers({ "X-Content-Type-Options": "nosniff" });
  for (const name of PASS_HEADERS) {
    const value = res.headers.get(name);
    if (value) out.set(name, value);
  }
  return new Response(res.body, { status: res.status, headers: out });
}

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
