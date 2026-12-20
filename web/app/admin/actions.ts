"use server";

import { revalidatePath } from "next/cache";
import { api, fieldErrors } from "@/lib/api";
import { verifyAdmin } from "@/lib/dal";
import type { Course, LessonAdmin } from "@/lib/types";

// Every action checks the role itself (the page check does not protect an action),
// then calls the API with the admin's token. The API checks the role again.

export type FormResult<T = undefined> =
  | { ok: true; data: T }
  | { ok: false; error?: string; fields: Record<string, string> };

async function adminToken(): Promise<string | null> {
  const user = await verifyAdmin();
  return user?.token ?? null;
}

const notAdmin = { ok: false as const, error: "Only an administrator can do this", fields: {} };

export type CourseInput = {
  id: string;
  title: string;
  description: string;
  credits: number;
  level: string;
  isElective: boolean;
};

export async function saveCourse(input: CourseInput, isNew: boolean): Promise<FormResult<Course>> {
  const token = await adminToken();
  if (!token) return notAdmin;
  const { id, ...rest } = input;
  const res = isNew
    ? await api<Course>("/courses", { method: "POST", token, json: input })
    : await api<Course>(`/courses/${encodeURIComponent(id)}`, { method: "PUT", token, json: rest });
  if (!res.ok) {
    if (res.status === 409) return { ok: false, fields: { id: res.problem.detail } };
    return { ok: false, error: res.status === 422 ? undefined : res.problem.detail, fields: fieldErrors(res.problem) };
  }
  revalidatePath("/admin/courses");
  revalidatePath("/courses");
  return { ok: true, data: res.data };
}

export async function deleteCourse(id: string): Promise<FormResult> {
  const token = await adminToken();
  if (!token) return notAdmin;
  const res = await api<void>(`/courses/${encodeURIComponent(id)}`, { method: "DELETE", token });
  if (!res.ok) return { ok: false, error: res.problem.detail, fields: {} };
  revalidatePath("/admin/courses");
  return { ok: true, data: undefined };
}

export type LessonInput = {
  title: string;
  description: string;
  durationSeconds: number;
  position: number | null;
  isPreview: boolean;
};

export async function saveLesson(
  courseId: string,
  lessonId: number | null,
  input: LessonInput,
): Promise<FormResult<LessonAdmin>> {
  const token = await adminToken();
  if (!token) return notAdmin;
  const res =
    lessonId === null
      ? await api<LessonAdmin>(`/courses/${encodeURIComponent(courseId)}/lessons`, { method: "POST", token, json: input })
      : await api<LessonAdmin>(`/lessons/${Number(lessonId)}`, { method: "PUT", token, json: input });
  if (!res.ok) {
    return { ok: false, error: res.status === 422 ? undefined : res.problem.detail, fields: fieldErrors(res.problem) };
  }
  revalidatePath(`/admin/courses/${courseId}/lessons`);
  return { ok: true, data: res.data };
}

export async function deleteLesson(courseId: string, lessonId: number): Promise<FormResult> {
  const token = await adminToken();
  if (!token) return notAdmin;
  const res = await api<void>(`/lessons/${Number(lessonId)}`, { method: "DELETE", token });
  if (!res.ok) return { ok: false, error: res.problem.detail, fields: {} };
  revalidatePath(`/admin/courses/${courseId}/lessons`);
  return { ok: true, data: undefined };
}
