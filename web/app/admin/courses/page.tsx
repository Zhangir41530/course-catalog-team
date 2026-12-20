import type { Metadata } from "next";
import { Suspense } from "react";
import { RowsSkeleton } from "@/components/Skeletons";
import { Forbidden } from "@/components/Forbidden";
import { CourseManager } from "@/components/admin/CourseManager";
import { allCourses } from "@/lib/admin-data";
import { verifyAdmin } from "@/lib/dal";

export const metadata: Metadata = { title: "Manage courses" };

async function Courses() {
  return <CourseManager initialCourses={await allCourses()} />;
}

export default async function AdminCoursesPage() {
  const admin = await verifyAdmin(); // the real check: proxy.ts only redirects guests early
  if (!admin) return <Forbidden />;
  return (
    <section className="flex flex-col gap-6">
      <header>
        <h1 className="text-3xl font-bold">Manage courses</h1>
        <p className="text-muted-foreground">Create, edit and delete courses. Changes appear in the catalog at once.</p>
      </header>
      <Suspense fallback={<RowsSkeleton label="Loading courses" />}>
        <Courses />
      </Suspense>
    </section>
  );
}
