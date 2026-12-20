import type { Metadata } from "next";
import Link from "next/link";
import { notFound, redirect } from "next/navigation";
import { ArrowLeft, ChevronLeft, ChevronRight, Clock } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { CompletedToggle } from "@/components/CompletedToggle";
import { EnrollPrompt } from "@/components/EnrollPrompt";
import { LessonPlayer } from "@/components/LessonPlayer";
import { api } from "@/lib/api";
import { verifySession } from "@/lib/dal";
import { formatClock, type Course, type CourseProgress, type LessonDetail, type LessonPublic } from "@/lib/types";

type Props = { params: Promise<{ id: string; lessonId: string }> };

export const metadata: Metadata = { title: "Lesson" };

export default async function LessonPage({ params }: Props) {
  const { id, lessonId } = await params;
  if (!/^\d+$/.test(lessonId)) notFound();
  const user = await verifySession(); // a guest goes to /login?next=…

  const [courseRes, lessonsRes, lessonRes] = await Promise.all([
    api<Course>(`/courses/${encodeURIComponent(id)}`),
    api<LessonPublic[]>(`/courses/${encodeURIComponent(id)}/lessons`),
    api<LessonDetail>(`/lessons/${lessonId}`, { token: user.token }),
  ]);
  if (!courseRes.ok) {
    if (courseRes.status === 404 || courseRes.status === 422) notFound();
    throw new Error(courseRes.problem.detail);
  }
  const course = courseRes.data;
  if (!lessonRes.ok && lessonRes.status === 401) {
    redirect(`/auth/expired?next=${encodeURIComponent(`/courses/${id}/lessons/${lessonId}`)}`);
  }
  if (!lessonRes.ok && lessonRes.status === 404) notFound();

  const lessons = lessonsRes.ok ? lessonsRes.data : [];
  const index = lessons.findIndex((l) => l.id === Number(lessonId));
  const prev = index > 0 ? lessons[index - 1] : undefined;
  const next = index >= 0 ? lessons[index + 1] : undefined;
  const header = (
    <Link
      href={`/courses/${course.id}`}
      className="flex w-fit items-center gap-1 text-sm font-medium text-primary hover:underline"
    >
      <ArrowLeft aria-hidden className="size-4" /> {course.title}
    </Link>
  );

  if (!lessonRes.ok) {
    if (lessonRes.status !== 403) throw new Error(lessonRes.problem.detail);
    const publicLesson = lessons[index];
    return (
      <article className="flex flex-col gap-6">
        {header}
        <h1 className="text-3xl font-bold">{publicLesson?.title ?? "Lesson"}</h1>
        <EnrollPrompt courseId={course.id} canEnroll={user.studentId !== null} />
      </article>
    );
  }

  const lesson = lessonRes.data;
  if (lesson.courseId !== course.id) notFound();

  let enrolled = false;
  let completed = false;
  if (user.studentId !== null) {
    const prog = await api<CourseProgress>(`/courses/${encodeURIComponent(course.id)}/progress`, {
      token: user.token,
    });
    if (prog.ok) {
      completed = prog.data.completedLessonIds.includes(lesson.id);
    }
    const mine = await api<{ courseId: string }[]>(`/students/${user.studentId}/enrollments`, { token: user.token });
    if (mine.ok) enrolled = mine.data.some((e) => e.courseId === course.id);
  }

  return (
    <article className="flex flex-col gap-6">
      {header}
      <div className="flex flex-col gap-2">
        <div className="flex flex-wrap items-center gap-2 text-sm text-muted-foreground">
          <span>Lesson {lesson.position}</span>
          <span className="flex items-center gap-1">
            <Clock aria-hidden className="size-3.5" /> {formatClock(lesson.durationSeconds)}
          </span>
          {lesson.isPreview && <Badge variant="accent">Preview</Badge>}
        </div>
        <h1 className="text-3xl font-bold">{lesson.title}</h1>
      </div>

      {lesson.hasVideo ? (
        <LessonPlayer
          lessonId={lesson.id}
          title={lesson.title}
          startAt={lesson.positionSeconds ?? 0}
          trackPosition={user.studentId !== null}
        />
      ) : (
        <p className="rounded-xl border border-dashed p-5 text-sm text-muted-foreground">
          This lesson is a draft: it has no video yet.
        </p>
      )}

      {enrolled ? (
        <CompletedToggle courseId={course.id} lessonId={lesson.id} initial={completed} />
      ) : user.studentId !== null ? (
        <p className="text-sm text-muted-foreground">
          This is a free preview. Enroll in the course to mark lessons as completed.
        </p>
      ) : null}

      {/* plain text: React escapes it (SEC-05) */}
      {lesson.description && (
        <p className="max-w-3xl whitespace-pre-line text-muted-foreground">{lesson.description}</p>
      )}

      <nav aria-label="Lessons" className="flex flex-wrap justify-between gap-3 border-t pt-4">
        {prev ? (
          <Button asChild variant="outline">
            <Link href={`/courses/${course.id}/lessons/${prev.id}`}>
              <ChevronLeft aria-hidden /> {prev.title}
            </Link>
          </Button>
        ) : (
          <span />
        )}
        {next && (
          <Button asChild variant="outline">
            <Link href={`/courses/${course.id}/lessons/${next.id}`}>
              {next.title} <ChevronRight aria-hidden />
            </Link>
          </Button>
        )}
      </nav>
    </article>
  );
}
