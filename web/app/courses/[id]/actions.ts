"use server";

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";
import { api } from "@/lib/api";
import { requireToken } from "@/lib/dal";
import type { Course } from "@/lib/types";

// Every action reads the cookie itself and calls the API with the Bearer token:
// the token never reaches the browser. Next.js checks Origin for Server Actions.

export type ActionResult<T> = ({ ok: true } & T) | { ok: false; error: string };

function expired(courseId: string): never {
  redirect(`/auth/expired?next=${encodeURIComponent(`/courses/${courseId}`)}`);
}

async function enrolledCount(courseId: string): Promise<number | null> {
  const res = await api<Course>(`/courses/${encodeURIComponent(courseId)}`);
  return res.ok ? res.data.enrolledCount : null;
}

export async function likeCourse(courseId: string): Promise<ActionResult<{ likes: number }>> {
  const token = await requireToken(`/courses/${courseId}`);
  const res = await api<{ id: string; likes: number }>(`/courses/${encodeURIComponent(courseId)}/like`, {
    method: "POST",
    token,
  });
  if (!res.ok) {
    if (res.status === 401) expired(courseId);
    return { ok: false, error: res.problem.detail };
  }
  return { ok: true, likes: res.data.likes };
}

export async function enroll(
  courseId: string,
): Promise<ActionResult<{ enrollmentId: number; enrolledCount: number | null }>> {
  const token = await requireToken(`/courses/${courseId}`);
  const res = await api<{ id: number }>("/enrollments", { method: "POST", token, json: { courseId } });
  if (!res.ok) {
    if (res.status === 401) expired(courseId);
    return { ok: false, error: res.problem.detail };
  }
  revalidatePath("/my-courses");
  return { ok: true, enrollmentId: res.data.id, enrolledCount: await enrolledCount(courseId) };
}

export async function cancelEnrollment(
  enrollmentId: number,
  courseId: string,
): Promise<ActionResult<{ enrolledCount: number | null }>> {
  const token = await requireToken(`/courses/${courseId}`);
  const res = await api<void>(`/enrollments/${Number(enrollmentId)}`, { method: "DELETE", token });
  if (!res.ok) {
    if (res.status === 401) expired(courseId);
    return { ok: false, error: res.problem.detail };
  }
  revalidatePath("/my-courses");
  return { ok: true, enrolledCount: await enrolledCount(courseId) };
}

/** Extra feature "Favorites": PUT adds, DELETE removes (students only). */
export async function setFavorite(courseId: string, on: boolean): Promise<ActionResult<{ favorite: boolean }>> {
  const token = await requireToken(`/courses/${courseId}`);
  const res = await api<void>(`/courses/${encodeURIComponent(courseId)}/favorite`, {
    method: on ? "PUT" : "DELETE",
    token,
  });
  if (!res.ok && !(res.status === 404 && !on)) {
    if (res.status === 401) expired(courseId);
    return { ok: false, error: res.problem.detail };
  }
  revalidatePath("/favorites");
  return { ok: true, favorite: on };
}
