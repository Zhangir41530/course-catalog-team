import "server-only";
import { api } from "@/lib/api";
import type { Course } from "@/lib/types";

/** All courses for the admin table (the API gives at most 100 per page). */
export async function allCourses(): Promise<Course[]> {
  const out: Course[] = [];
  for (let page = 1; page <= 50; page++) {
    const res = await api<Course[]>(`/courses?sort=title&page_size=100&page=${page}`);
    if (!res.ok) throw new Error(res.problem.detail);
    out.push(...res.data);
    const total = Number(res.headers.get("x-total-count") ?? out.length);
    if (out.length >= total || res.data.length === 0) break;
  }
  return out;
}
