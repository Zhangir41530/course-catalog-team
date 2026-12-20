// Suspense fallbacks (UI-01). Pages use <Suspense> instead of loading.tsx so
// that a missing course can still answer with HTTP 404 before streaming starts.

export function CardsSkeleton({ count = 6, label = "Loading courses" }: { count?: number; label?: string }) {
  return (
    <div role="status" aria-label={label} className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
      {Array.from({ length: count }, (_, i) => (
        <div key={i} className="h-52 animate-pulse rounded-xl border bg-muted" />
      ))}
    </div>
  );
}

export function RowsSkeleton({ count = 4, label = "Loading" }: { count?: number; label?: string }) {
  return (
    <div role="status" aria-label={label} className="flex flex-col gap-3">
      {Array.from({ length: count }, (_, i) => (
        <div key={i} className="h-16 animate-pulse rounded-xl border bg-muted" />
      ))}
    </div>
  );
}
