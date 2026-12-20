import type { Metadata } from "next";
import Link from "next/link";
import { redirect } from "next/navigation";
import { Suspense } from "react";
import { RowsSkeleton } from "@/components/Skeletons";
import { Button } from "@/components/ui/button";
import { LevelBadge } from "@/components/LevelBadge";
import { CancelEnrollmentButton } from "@/components/CancelEnrollmentButton";
import { ProgressBar } from "@/components/ProgressBar";
import { verifySession } from "@/lib/dal";
import { GraphQLRequestError, gql } from "@/lib/graphql";
import type { Level } from "@/lib/types";

export const metadata: Metadata = { title: "My courses" };

// One GraphQL query: the signed-in student's enrollments with their courses.
// "me" comes from the token, so other people's enrollments cannot be asked for.
const MY_COURSES = /* GraphQL */ `
  query MyCourses {
    me {
      student {
        name
        enrollments {
          id
          createdAt
          course { id title level credits }
          progress { completedLessons totalLessons percent nextLessonId }
        }
      }
    }
  }
`;

type Data = {
  me: {
    student: {
      name: string;
      enrollments: {
        id: string;
        createdAt: string;
        course: { id: string; title: string; level: Level; credits: number } | null;
        progress: { completedLessons: number; totalLessons: number; percent: number; nextLessonId: string | null };
      }[];
    } | null;
  };
};

const dateFormat = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "long", year: "numeric" });

export default async function MyCoursesPage() {
  const user = await verifySession();
  return (
    <Suspense fallback={<RowsSkeleton count={3} label="Loading your courses" />}>
      <MyCourses token={user.token} />
    </Suspense>
  );
}

async function MyCourses({ token }: { token: string }) {
  let data: Data;
  try {
    data = await gql<Data>(MY_COURSES, {}, token);
  } catch (err) {
    if (err instanceof GraphQLRequestError && err.unauthenticated) {
      redirect("/auth/expired?next=%2Fmy-courses");
    }
    throw err;
  }

  const student = data.me.student;
  if (!student) {
    return (
      <div className="flex flex-col gap-4">
        <h1 className="text-3xl font-bold">My courses</h1>
        <p className="text-muted-foreground">Administrator accounts have no enrollments of their own.</p>
      </div>
    );
  }

  return (
    <section className="flex flex-col gap-6">
      <header>
        <h1 className="text-3xl font-bold">My courses</h1>
        <p className="text-muted-foreground">
          {student.enrollments.length
            ? `${student.name}, you are enrolled in ${student.enrollments.length} course${student.enrollments.length === 1 ? "" : "s"}.`
            : `${student.name}, you have no courses yet.`}
        </p>
      </header>

      {student.enrollments.length === 0 ? (
        <div className="flex flex-col items-start gap-3 rounded-xl border border-dashed p-8">
          <p className="font-semibold">Nothing here yet.</p>
          <p className="text-sm text-muted-foreground">Find a course in the catalog and press Enroll.</p>
          <Button asChild>
            <Link href="/courses">Go to the catalog</Link>
          </Button>
        </div>
      ) : (
        <ul className="flex flex-col gap-3">
          {student.enrollments.map(({ id, createdAt, course, progress }) =>
            course ? (
              <li key={id} className="flex flex-wrap items-center gap-4 rounded-xl border bg-card p-5">
                <div className="flex min-w-0 flex-1 flex-col gap-1">
                  <Link href={`/courses/${course.id}`} className="text-lg font-semibold hover:text-primary">
                    {course.title}
                  </Link>
                  <div className="flex flex-wrap items-center gap-2 text-sm text-muted-foreground">
                    <LevelBadge level={course.level} />
                    <span>{course.credits} credits</span>
                    <span>· enrolled {dateFormat.format(new Date(createdAt))}</span>
                  </div>
                  {progress.totalLessons > 0 ? (
                    <div className="mt-2 flex flex-col gap-1">
                      <span className="text-xs text-muted-foreground">
                        {progress.completedLessons} of {progress.totalLessons} lessons
                      </span>
                      <ProgressBar percent={progress.percent} label={`Progress in ${course.title}`} />
                    </div>
                  ) : (
                    <span className="text-xs text-muted-foreground">No video lessons yet</span>
                  )}
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  {progress.nextLessonId && (
                    <Button asChild size="sm">
                      <Link href={`/courses/${course.id}/lessons/${progress.nextLessonId}`}>
                        {progress.completedLessons ? "Continue" : "Start"}
                      </Link>
                    </Button>
                  )}
                  <CancelEnrollmentButton enrollmentId={Number(id)} courseId={course.id} />
                </div>
              </li>
            ) : null,
          )}
        </ul>
      )}
    </section>
  );
}
