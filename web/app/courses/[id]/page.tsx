import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { Suspense } from "react";
import { ArrowLeft, Clock, Eye, Lock, PlayCircle } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { LevelBadge } from "@/components/LevelBadge";
import { CourseActions } from "@/components/CourseActions";
import { RowsSkeleton } from "@/components/Skeletons";
import { api } from "@/lib/api";
import { getOptionalUser } from "@/lib/dal";
import { readSession } from "@/lib/session";
import { formatClock, formatDuration, type Course, type EnrollmentWithCourse, type LessonPublic } from "@/lib/types";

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
  if (user?.studentId) {
    const token = await readSession();
    const mine = await api<EnrollmentWithCourse[]>(`/students/${user.studentId}/enrollments`, { token });
    if (mine.ok) enrollmentId = mine.data.find((e) => e.courseId === course.id)?.id ?? null;
  }
  const canWatchAll = user?.role === "admin" || enrollmentId !== null;

  return (
    <div className="grid gap-8 lg:grid-cols-[1fr_20rem]">
      <section aria-labelledby="lessons" className="flex flex-col gap-3">
        <h2 id="lessons" className="flex items-center gap-3 text-xl font-bold">
          Lessons
          <span className="text-sm font-normal text-muted-foreground">
            {lessons.length} · {formatDuration(course.durationSeconds)}
          </span>
        </h2>
        {lessons.length === 0 ? (
          <p className="rounded-xl border border-dashed p-5 text-sm text-muted-foreground">
            Video lessons for this course are being prepared.
          </p>
        ) : (
          <ol className="flex flex-col divide-y rounded-xl border bg-card">
            {lessons.map((l) => {
              const open = canWatchAll || l.isPreview;
              return (
                <li key={l.id} className="flex items-center gap-3 px-4 py-3">
                  <span className="w-6 text-sm text-muted-foreground">{l.position}</span>
                  {open ? (
                    <PlayCircle aria-hidden className="size-5 text-primary" />
                  ) : (
                    <Lock aria-hidden className="size-5 text-muted-foreground" />
                  )}
                  <span className="flex-1 font-medium">
                    {l.title}
                    {!open && <span className="sr-only"> (enroll to watch)</span>}
                  </span>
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

      <CourseActions
        courseId={course.id}
        initialLikes={course.likes}
        initialEnrolled={course.enrolledCount}
        initialEnrollmentId={enrollmentId}
        signedIn={user !== null}
        canEnroll={user === null || user.studentId !== null}
      />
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
