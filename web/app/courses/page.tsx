import type { Metadata } from "next";
import { Suspense } from "react";
import { api } from "@/lib/api";
import { apiQuery, parseCatalogQuery } from "@/lib/catalog";
import { CatalogBrowser } from "@/components/CatalogBrowser";
import { CardsSkeleton } from "@/components/Skeletons";
import type { Course } from "@/lib/types";

export const metadata: Metadata = { title: "Catalog" };

type SearchParams = Promise<Record<string, string | string[] | undefined>>;

// Server Component: the first page comes ready in the HTML. Changing the
// filter, sorting or page afterwards is done by CatalogBrowser in the browser.
async function Catalog({ searchParams }: { searchParams: SearchParams }) {
  const query = parseCatalogQuery(await searchParams);
  const res = await api<Course[]>(`/courses?${apiQuery(query)}`);
  if (!res.ok) throw new Error(res.problem.detail);
  const total = Number(res.headers.get("x-total-count") ?? res.data.length);
  return <CatalogBrowser initialQuery={query} initialCourses={res.data} initialTotal={total} />;
}

export default function CoursesPage({ searchParams }: { searchParams: SearchParams }) {
  return (
    <section className="flex flex-col gap-8">
      <header className="flex flex-col gap-2">
        <h1 className="text-3xl font-bold sm:text-4xl">Course catalog</h1>
        <p className="text-muted-foreground">Every course of the program. Filter by level, show only electives, sort.</p>
      </header>
      <Suspense fallback={<CardsSkeleton />}>
        <Catalog searchParams={searchParams} />
      </Suspense>
    </section>
  );
}
