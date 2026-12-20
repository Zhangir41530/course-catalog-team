import { LEVELS, type CourseSort, type Level } from "@/lib/types";

export const PAGE_SIZE = 9;

export type CatalogQuery = {
  level: Level | null;
  elective: boolean;
  sort: CourseSort;
  page: number;
};

// The URL is the source of truth for the filter, so a filtered page can be shared.
export function parseCatalogQuery(params: Record<string, string | string[] | undefined>): CatalogQuery {
  const one = (v: string | string[] | undefined) => (Array.isArray(v) ? v[0] : v);
  const level = one(params.level);
  const sort = one(params.sort);
  const page = Number(one(params.page) ?? "1");
  return {
    level: LEVELS.includes(level as Level) ? (level as Level) : null,
    elective: one(params.elective) === "true",
    sort: sort === "popular" ? "popular" : "title",
    page: Number.isInteger(page) && page >= 1 ? page : 1,
  };
}

/** The API query string (is_elective, page_size: snake_case, as the API expects). */
export function apiQuery(q: CatalogQuery): string {
  const p = new URLSearchParams({ sort: q.sort, page: String(q.page), page_size: String(PAGE_SIZE) });
  if (q.level) p.set("level", q.level);
  if (q.elective) p.set("is_elective", "true");
  return p.toString();
}

/** The page's own query string (short names for people). */
export function pageQuery(q: CatalogQuery): string {
  const p = new URLSearchParams();
  if (q.level) p.set("level", q.level);
  if (q.elective) p.set("elective", "true");
  if (q.sort !== "title") p.set("sort", q.sort);
  if (q.page > 1) p.set("page", String(q.page));
  const s = p.toString();
  return s ? `?${s}` : "";
}
