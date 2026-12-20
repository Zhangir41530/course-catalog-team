"use server";

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";
import { api } from "@/lib/api";
import { requireToken } from "@/lib/dal";
import type { CourseProgress } from "@/lib/types";

type Result = { ok: true; completed: boolean; percent: number } | { ok: false; error: string };

function lessonPath(courseId: string, lessonId: number) {
  return `/courses/${courseId}/lessons/${lessonId}`;
}

/** VID-05: the "Completed" toggle. */
export async function setCompleted(courseId: string, lessonId: number, completed: boolean): Promise<Result> {
  const back = lessonPath(courseId, lessonId);
  const token = await requireToken(back);
  const res = await api<CourseProgress>(`/lessons/${Number(lessonId)}/progress`, {
    method: "PUT",
    token,
    json: { completed },
  });
  if (!res.ok) {
    if (res.status === 401) redirect(`/auth/expired?next=${encodeURIComponent(back)}`);
    return { ok: false, error: res.problem.detail };
  }
  revalidatePath(`/courses/${courseId}`);
  revalidatePath("/my-courses");
  return { ok: true, completed, percent: res.data.percent };
}

/** Extra feature "Resume": the player reports where it stopped. Failures are silent. */
export async function savePosition(lessonId: number, seconds: number): Promise<void> {
  const token = await requireToken("/my-courses");
  await api<void>(`/lessons/${Number(lessonId)}/position`, {
    method: "PUT",
    token,
    json: { positionSeconds: Math.max(0, Math.floor(seconds)) },
  }).catch(() => undefined);
}
