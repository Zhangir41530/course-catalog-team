import type { Metadata } from "next";
import Link from "next/link";
import { redirect } from "next/navigation";
import { Suspense } from "react";
import { CourseCard } from "@/components/CourseCard";
import { RowsSkeleton } from "@/components/Skeletons";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api";
import { verifySession } from "@/lib/dal";
import type { Course } from "@/lib/types";

export const metadata: Metadata = { title: "Favorites" };

// Extra feature "Favorites" (skeleton for week 12): the signed-in student's own list.
export default async function FavoritesPage() {
  const user = await verifySession();
  return (
    <section className="flex flex-col gap-6">
      <header>
        <h1 className="text-3xl font-bold">Favorites</h1>
        <p className="text-muted-foreground">Courses you starred to come back to later.</p>
      </header>
      {user.studentId === null ? (
        <p className="text-muted-foreground">Administrator accounts have no favorites.</p>
      ) : (
        <Suspense fallback={<RowsSkeleton count={3} label="Loading favorites" />}>
          <FavoriteList token={user.token} />
        </Suspense>
      )}
    </section>
  );
}

async function FavoriteList({ token }: { token: string }) {
  const res = await api<Course[]>("/me/favorites", { token });
  if (!res.ok) {
    if (res.status === 401) redirect("/auth/expired?next=%2Ffavorites");
    throw new Error(res.problem.detail);
  }
  if (res.data.length === 0) {
    return (
      <div className="flex flex-col items-start gap-3 rounded-xl border border-dashed p-8">
        <p className="font-semibold">No favorites yet.</p>
        <p className="text-sm text-muted-foreground">Open a course and press “Add to favorites”.</p>
        <Button asChild>
          <Link href="/courses">Go to the catalog</Link>
        </Button>
      </div>
    );
  }
  return (
    <ul className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
      {res.data.map((c) => (
        <li key={c.id}>
          <CourseCard course={c} />
        </li>
      ))}
    </ul>
  );
}
