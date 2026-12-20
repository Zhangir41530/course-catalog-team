import "server-only";

// Read on the Next.js server only, when a request needs it (not at build time).
// In Compose this is http://api:8000.
export function apiBase(): string {
  const url = process.env.API_URL;
  if (!url) throw new Error("API_URL is not set (see .env.example)");
  return url.replace(/\/$/, "");
}

// How long the session cookie lives. It outlives the 15-minute token on purpose:
// that way we can tell "session expired" apart from "never signed in" (FR-04).
export const COOKIE_MAX_AGE = 12 * 60 * 60;
