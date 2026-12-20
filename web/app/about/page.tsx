import type { Metadata } from "next";

export const metadata: Metadata = { title: "About" };

export default function AboutPage() {
  return (
    <article className="mx-auto flex max-w-2xl flex-col gap-5">
      <h1 className="text-3xl font-bold">About Studium</h1>
      <p className="text-muted-foreground">
        Studium is the final project of our team in the Advanced Web Technologies course. It is a catalog of video
        courses: guests browse it, students enroll and learn, administrators manage courses and lessons.
      </p>
      <h2 className="text-xl font-bold">What it is built with</h2>
      <ul className="list-disc space-y-1 pl-6 text-muted-foreground">
        <li>Next.js 16 with Server Components and Server Actions, Tailwind CSS and shadcn/ui</li>
        <li>FastAPI with REST and GraphQL (Strawberry), PostgreSQL, SQLAlchemy and Alembic</li>
        <li>Sign-in with a short-lived JWT kept in an httpOnly cookie on the Next.js side</li>
      </ul>
      <p className="text-sm text-muted-foreground">
        The source code, the architecture notes and the check script are in the team repository.
      </p>
    </article>
  );
}
