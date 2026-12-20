// Only a path inside this site may be used after sign-in (SEC-07):
// "/courses/x" is fine; "//evil.example", "https://evil.example", "/\\evil" are not.
export function safeNext(value: unknown, fallback = "/my-courses"): string {
  if (typeof value !== "string" || value.length === 0 || value.length > 512) return fallback;
  if (!value.startsWith("/") || value.startsWith("//") || value.startsWith("/\\")) return fallback;
  // control characters and backslashes can be read as a host by some browsers
  if (/[\u0000-\u001f\\]/.test(value)) return fallback;
  try {
    const url = new URL(value, "http://local.invalid");
    if (url.origin !== "http://local.invalid") return fallback;
    return url.pathname + url.search + url.hash;
  } catch {
    return fallback;
  }
}
