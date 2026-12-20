"use client";

// Last resort, if even the root layout failed (for example, the API is down
// while the header asks who is signed in).
export default function GlobalError({ reset }: { error: Error; reset: () => void }) {
  return (
    <html lang="en">
      <body style={{ fontFamily: "system-ui, sans-serif", padding: "3rem", maxWidth: "36rem", margin: "0 auto" }}>
        <div role="alert">
          <h1>Something went wrong</h1>
          <p>The service is not answering right now. Try again in a moment.</p>
          <button type="button" onClick={() => reset()} style={{ padding: "0.5rem 1.25rem", borderRadius: "999px" }}>
            Retry
          </button>
        </div>
      </body>
    </html>
  );
}
