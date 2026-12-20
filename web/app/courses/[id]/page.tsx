import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { Suspense } from "react";
import { ArrowLeft, CheckCircle2, Clock, Eye, Lock, PlayCircle } from "lucide-react";
import { Button } from "@/components/ui/button";
import { FavoriteButton } from "@/components/FavoriteButton";
import { ProgressBar } from "@/components/ProgressBar";
import { Badge } from "@/components/ui/badge";
import { LevelBadge } from "@/components/LevelBadge";
import { CourseActions } from "@/components/CourseActions";
import { RowsSkeleton } from "@/components/Skeletons";
import { api } from "@/lib/api";
import { getOptionalUser } from "@/lib/dal";
import { readSession } from "@/lib/session";
import {
  formatClock,
  formatDuration,
  type Course,
  type CourseProgress,
  type EnrollmentWithCourse,
  type LessonPublic,
} from "@/lib/types";

type Props = { params: Promise<{ id: string }> };

async function loadCourse(id: string): Promise<Course> {
  const res = await api<Course>(`/courses/${encodeURIComponent(id)}`);
  if (!res.ok) {
    if (res.status === 404 || res.status === 422) notFound();
    throw new Error(res.problem.detail);
  }
  return res.data;
}

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { id } = await params;
  const res = await api<Course>(`/courses/${encodeURIComponent(id)}`).catch(() => null);
  return res?.ok ? { title: res.data.title, description: res.data.description.slice(0, 160) } : {};
}

/** Lessons and the buttons: they depend on who is looking, so they stream in. */
async function CourseBody({ course }: { course: Course }) {
  const user = await getOptionalUser();
  const lessonsRes = await api<LessonPublic[]>(`/courses/${encodeURIComponent(course.id)}/lessons`);
  if (!lessonsRes.ok) throw new Error(lessonsRes.problem.detail);
  // the admin's own token would show drafts here; the public page shows the public list
  const lessons = lessonsRes.data;

  let enrollmentId: number | null = null;
  let progress: CourseProgress | null = null;
  let favorite = false;
  if (user?.studentId) {
    const token = await readSession();
    const [mine, prog, favs] = await Promise.all([
      api<EnrollmentWithCourse[]>(`/students/${user.studentId}/enrollments`, { token }),
      api<CourseProgress>(`/courses/${encodeURIComponent(course.id)}/progress`, { token }),
      api<Course[]>("/me/favorites", { token }),
    ]);
    if (mine.ok) enrollmentId = mine.data.find((e) => e.courseId === course.id)?.id ?? null;
    if (prog.ok) progress = prog.data;
    if (favs.ok) favorite = favs.data.some((c) => c.id === course.id);
  }
  const canWatchAll = user?.role === "admin" || enrollmentId !== null;
  const done = new Set(progress?.completedLessonIds ?? []);
  const first = lessons[0];
  // "Start" before the first mark, "Continue" after it; when all are done, back to the first
  const startId = progress?.nextLessonId ?? first?.id;
  const startLabel = !progress?.completedLessons ? "Start" : progress.nextLessonId ? "Continue" : "Watch again";

  return (
    <div className="grid gap-8 lg:grid-cols-[1fr_20rem]">
      <section aria-labelledby="lessons" className="flex flex-col gap-3">
        <h2 id="lessons" className="flex items-center gap-3 text-xl font-bold">
          Lessons
          <span className="text-sm font-normal text-muted-foreground">
            {lessons.length} · {formatDuration(course.durationSeconds)}
          </span>
        </h2>
        {enrollmentId !== null && progress && lessons.length > 0 && (
          <div className="flex flex-wrap items-center gap-4 rounded-xl border bg-card p-4">
            <div className="flex min-w-48 flex-1 flex-col gap-1">
              <span className="text-sm text-muted-foreground">
                {progress.completedLessons} of {progress.totalLessons} lessons completed
              </span>
              <ProgressBar percent={progress.percent} label="Course progress" />
            </div>
            {startId !== undefined && (
              <Button asChild>
                <Link href={`/courses/${course.id}/lessons/${startId}`}>{startLabel}</Link>
              </Button>
            )}
          </div>
        )}
        {lessons.length === 0 ? (
          <p className="rounded-xl border border-dashed p-5 text-sm text-muted-foreground">
            Video lessons for this course are being prepared.
          </p>
        ) : (
          <ol className="flex flex-col divide-y rounded-xl border bg-card">
            {lessons.map((l) => {
              const open = canWatchAll || l.isPreview;
              const completed = done.has(l.id);
              return (
                <li key={l.id} className="flex items-center gap-3 px-4 py-3">
                  <span className="w-6 text-sm text-muted-foreground">{l.position}</span>
                  {completed ? (
                    <CheckCircle2 aria-hidden className="size-5 text-success" />
                  ) : open ? (
                    <PlayCircle aria-hidden className="size-5 text-primary" />
                  ) : (
                    <Lock aria-hidden className="size-5 text-muted-foreground" />
                  )}
                  <Link
                    href={`/courses/${course.id}/lessons/${l.id}`}
                    className="flex-1 font-medium hover:text-primary hover:underline"
                  >
                    {l.title}
                    {completed && <span className="sr-only"> (completed)</span>}
                    {!open && <span className="sr-only"> (enroll to watch)</span>}
                  </Link>
                  {l.isPreview && (
                    <Badge variant="accent">
                      <Eye aria-hidden className="size-3" /> Preview
                    </Badge>
                  )}
                  <span className="flex items-center gap-1 text-sm text-muted-foreground">
                    <Clock aria-hidden className="size-3.5" />
                    {formatClock(l.durationSeconds)}
                  </span>
                </li>
              );
            })}
          </ol>
        )}
      </section>

      <div className="flex flex-col gap-3">
      <CourseActions
        courseId={course.id}
        initialLikes={course.likes}
        initialEnrolled={course.enrolledCount}
        initialEnrollmentId={enrollmentId}
        signedIn={user !== null}
        canEnroll={user === null || user.studentId !== null}
      />
      {user?.studentId != null && <FavoriteButton courseId={course.id} initial={favorite} />}
      </div>
    </div>
  );
}

export default async function CoursePage({ params }: Props) {
  const { id } = await params;
  // read before anything streams, so a missing course answers 404
  const course = await loadCourse(id);

  return (
    <article className="flex flex-col gap-8">
      <Link href="/courses" className="flex w-fit items-center gap-1 text-sm font-medium text-primary hover:underline">
        <ArrowLeft aria-hidden className="size-4" /> All courses
      </Link>
      <div className="flex flex-col gap-5">
        <div className="flex flex-wrap items-center gap-2">
          <LevelBadge level={course.level} />
          {course.isElective && <Badge variant="accent">Elective</Badge>}
          <Badge variant="outline">{course.credits} credits</Badge>
        </div>
        <h1 className="text-3xl font-bold sm:text-4xl">{course.title}</h1>
        {/* plain text: React escapes it, so <script> in a description shows as text (SEC-05) */}
        <p className="max-w-2xl whitespace-pre-line text-lg text-muted-foreground">
          {course.description || "The description will appear soon."}
        </p>
      </div>
      <Suspense fallback={<RowsSkeleton label="Loading lessons" />}>
        <CourseBody course={course} />
      </Suspense>
    </article>
  );
}
