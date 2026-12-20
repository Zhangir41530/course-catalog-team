import Link from "next/link";
import { Suspense } from "react";
import { ArrowRight, BookOpenCheck, PlayCircle, Sparkles } from "lucide-react";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api";
import type { CourseStats } from "@/lib/types";

async function Stats() {
  const stats = await api<CourseStats>("/stats/courses");
  if (!stats.ok) return null;
  return (
    <dl className="grid grid-cols-2 gap-3">
      {[
        { label: "Courses", value: stats.data.totalCourses },
        { label: "Electives", value: stats.data.electives },
        { label: "Enrollments", value: stats.data.totalEnrollments },
        { label: "Likes", value: stats.data.totalLikes },
      ].map((item) => (
        <div key={item.label} className="rounded-xl border bg-card p-5">
          <dt className="text-sm text-muted-foreground">{item.label}</dt>
          <dd className="mt-1 text-3xl font-bold text-primary" style={{ fontFamily: "var(--font-display)" }}>
            {item.value}
          </dd>
        </div>
      ))}
    </dl>
  );
}

export default function HomePage() {
  return (
    <div className="flex flex-col gap-14">
      <section className="grid items-center gap-10 lg:grid-cols-[1.3fr_1fr]">
        <div className="flex flex-col items-start gap-6">
          <span className="rounded-full bg-accent/35 px-3 py-1 text-xs font-semibold uppercase tracking-wider text-accent-foreground">
            Video courses for web developers
          </span>
          <h1 className="text-4xl font-bold leading-tight sm:text-5xl">
            Learn the whole web stack, one short lesson at a time.
          </h1>
          <p className="max-w-xl text-lg text-muted-foreground">
            Studium collects the courses of our program in one place: pick a course, enroll in a click and come
            back to the lesson where you stopped.
          </p>
          <div className="flex flex-wrap gap-3">
            <Button asChild size="lg">
              <Link href="/courses">
                Open the catalog <ArrowRight aria-hidden />
              </Link>
            </Button>
            <Button asChild size="lg" variant="outline">
              <Link href="/register">Create an account</Link>
            </Button>
          </div>
        </div>
        <Suspense fallback={<div role="status" aria-label="Loading figures" className="h-56 animate-pulse rounded-xl bg-muted" />}>
          <Stats />
        </Suspense>
      </section>

      <section aria-labelledby="how" className="flex flex-col gap-5">
        <h2 id="how" className="text-2xl font-bold">
          How it works
        </h2>
        <ol className="grid gap-4 md:grid-cols-3">
          {[
            { icon: BookOpenCheck, title: "Choose", text: "Filter the catalog by level and electives, sort by popularity." },
            { icon: PlayCircle, title: "Watch", text: "Enrolled students watch the video lessons and mark them as completed." },
            { icon: Sparkles, title: "Grow", text: "Your progress is saved, and the assistant suggests what to learn next." },
          ].map(({ icon: Icon, title, text }, i) => (
            <li key={title} className="flex gap-4 rounded-xl border bg-card p-5">
              <span className="grid size-10 shrink-0 place-items-center rounded-full bg-secondary text-primary">
                <Icon aria-hidden className="size-5" />
              </span>
              <div>
                <p className="font-semibold">
                  {i + 1}. {title}
                </p>
                <p className="text-sm text-muted-foreground">{text}</p>
              </div>
            </li>
          ))}
        </ol>
      </section>
    </div>
  );
}
