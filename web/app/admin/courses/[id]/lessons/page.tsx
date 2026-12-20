import type { Metadata } from "next";
import { Suspense } from "react";
import { RowsSkeleton } from "@/components/Skeletons";
import Link from "next/link";
import { notFound } from "next/navigation";
import { ArrowLeft } from "lucide-react";
import { Forbidden } from "@/components/Forbidden";
import { LessonManager } from "@/components/admin/LessonManager";
import { api } from "@/lib/api";
import { verifyAdmin } from "@/lib/dal";
import type { Course, LessonAdmin } from "@/lib/types";

export const metadata: Metadata = { title: "Lessons" };

async function Lessons({ courseId, token, maxMb }: { courseId: string; token: string; maxMb: number }) {
  const lessons = await api<LessonAdmin[]>(`/courses/${encodeURIComponent(courseId)}/lessons`, { token });
  if (!lessons.ok) throw new Error(lessons.problem.detail);
  return <LessonManager courseId={courseId} initialLessons={lessons.data} maxMb={maxMb} />;
}

export default async function AdminLessonsPage({ params }: { params: Promise<{ id: string }> }) {
  const admin = await verifyAdmin();
  if (!admin) return <Forbidden />;
  const { id } = await params;
  const course = await api<Course>(`/courses/${encodeURIComponent(id)}`);
  if (!course.ok) {
    if (course.status === 404) notFound();
    throw new Error(course.problem.detail);
  }
  const maxMb = Number(process.env.MAX_VIDEO_MB ?? "50") || 50;

  return (
    <section className="flex flex-col gap-6">
      <Link href="/admin/courses" className="flex w-fit items-center gap-1 text-sm font-medium text-primary hover:underline">
        <ArrowLeft aria-hidden className="size-4" /> All courses
      </Link>
      <header>
        <h1 className="text-3xl font-bold">Lessons: {course.data.title}</h1>
        <p className="text-muted-foreground">
          A lesson without a video is a draft: students do not see it until you upload the file.
        </p>
      </header>
      <Suspense fallback={<RowsSkeleton label="Loading lessons" />}>
        <Lessons courseId={id} token={admin.token} maxMb={maxMb} />
      </Suspense>
    </section>
  );
}
