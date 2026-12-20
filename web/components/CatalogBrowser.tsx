"use client";

import { useEffect, useRef, useState } from "react";
import { ChevronLeft, ChevronRight } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { CourseCard } from "@/components/CourseCard";
import { PAGE_SIZE, apiQuery, pageQuery, type CatalogQuery } from "@/lib/catalog";
import { LEVELS, LEVEL_LABEL, type Course, type CourseSort, type Level } from "@/lib/types";

// Public read straight from the API in the browser (CORS allows only our origin).
const PUBLIC_API = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

type State = { status: "ready" | "loading" | "error"; courses: Course[]; total: number };

export function CatalogBrowser({
  initialQuery,
  initialCourses,
  initialTotal,
}: {
  initialQuery: CatalogQuery;
  initialCourses: Course[];
  initialTotal: number;
}) {
  const [query, setQuery] = useState(initialQuery);
  const [state, setState] = useState<State>({ status: "ready", courses: initialCourses, total: initialTotal });
  const [attempt, setAttempt] = useState(0);
  const first = useRef(true);

  useEffect(() => {
    if (first.current) {
      first.current = false; // the server already rendered the first page
      return;
    }
    const controller = new AbortController();
    window.history.replaceState(null, "", `/courses${pageQuery(query)}`);
    setState((s) => ({ ...s, status: "loading" }));
    fetch(`${PUBLIC_API}/courses?${apiQuery(query)}`, { signal: controller.signal })
      .then(async (res) => {
        if (!res.ok) throw new Error(String(res.status));
        const courses = (await res.json()) as Course[];
        setState({ status: "ready", courses, total: Number(res.headers.get("x-total-count") ?? courses.length) });
      })
      .catch((err: unknown) => {
        if (err instanceof DOMException && err.name === "AbortError") return;
        setState((s) => ({ ...s, status: "error" }));
      });
    return () => controller.abort();
  }, [query, attempt]);

  const pages = Math.max(1, Math.ceil(state.total / PAGE_SIZE));
  const update = (patch: Partial<CatalogQuery>) => setQuery((q) => ({ ...q, page: 1, ...patch }));

  return (
    <div className="flex flex-col gap-6">
      <form
        role="search"
        aria-label="Filter courses"
        onSubmit={(e) => e.preventDefault()}
        className="flex flex-wrap items-end gap-4 rounded-xl border bg-card p-4"
      >
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="level">Level</Label>
          <select
            id="level"
            value={query.level ?? ""}
            onChange={(e) => update({ level: (e.target.value || null) as Level | null })}
            className="h-10 rounded-lg border border-input bg-card px-3"
          >
            <option value="">All levels</option>
            {LEVELS.map((l) => (
              <option key={l} value={l}>
                {LEVEL_LABEL[l]}
              </option>
            ))}
          </select>
        </div>
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="sort">Sort by</Label>
          <select
            id="sort"
            value={query.sort}
            onChange={(e) => update({ sort: e.target.value as CourseSort })}
            className="h-10 rounded-lg border border-input bg-card px-3"
          >
            <option value="title">Title (A–Z)</option>
            <option value="popular">Most liked</option>
          </select>
        </div>
        <label className="flex h-10 items-center gap-2 text-sm font-medium">
          <input
            type="checkbox"
            checked={query.elective}
            onChange={(e) => update({ elective: e.target.checked })}
            className="size-4 accent-[var(--primary)]"
          />
          Electives only
        </label>
        <p aria-live="polite" className="ml-auto text-sm text-muted-foreground">
          {state.status === "loading" ? "Loading…" : `${state.total} course${state.total === 1 ? "" : "s"}`}
        </p>
      </form>

      {state.status === "error" ? (
        <div role="alert" className="flex flex-col items-start gap-3 rounded-xl border bg-card p-6">
          <p>We could not load the courses. Check your connection and try again.</p>
          <Button variant="outline" onClick={() => setAttempt((n) => n + 1)}>
            Retry
          </Button>
        </div>
      ) : state.courses.length === 0 ? (
        <div className="flex flex-col items-start gap-3 rounded-xl border border-dashed p-8">
          <p className="font-semibold">No courses match these filters.</p>
          <p className="text-sm text-muted-foreground">Try another level or include all courses.</p>
          <Button variant="outline" onClick={() => setQuery({ level: null, elective: false, sort: "title", page: 1 })}>
            Reset filters
          </Button>
        </div>
      ) : (
        <ul
          className={`grid gap-4 sm:grid-cols-2 lg:grid-cols-3 ${state.status === "loading" ? "opacity-60" : ""}`}
          aria-busy={state.status === "loading"}
        >
          {state.courses.map((c) => (
            <li key={c.id}>
              <CourseCard course={c} />
            </li>
          ))}
        </ul>
      )}

      {pages > 1 && (
        <nav aria-label="Pages" className="flex items-center justify-center gap-3">
          <Button
            variant="outline"
            size="sm"
            disabled={query.page <= 1 || state.status === "loading"}
            onClick={() => setQuery((q) => ({ ...q, page: q.page - 1 }))}
          >
            <ChevronLeft aria-hidden /> Previous
          </Button>
          <span className="text-sm text-muted-foreground">
            Page {query.page} of {pages}
          </span>
          <Button
            variant="outline"
            size="sm"
            disabled={query.page >= pages || state.status === "loading"}
            onClick={() => setQuery((q) => ({ ...q, page: q.page + 1 }))}
          >
            Next <ChevronRight aria-hidden />
          </Button>
        </nav>
      )}
    </div>
  );
}
