import Link from "next/link";
import { Heart, Users } from "lucide-react";
import { Card, CardContent, CardFooter, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { LevelBadge } from "@/components/LevelBadge";
import { formatDuration, type Course } from "@/lib/types";

// No "use client": a card is plain markup. React escapes all text (SEC-05).
export function CourseCard({ course }: { course: Course }) {
  return (
    <Card className="group relative h-full transition-shadow hover:shadow-md">
      <CardHeader>
        <div className="flex flex-wrap items-center gap-2">
          <LevelBadge level={course.level} />
          {course.isElective && <Badge variant="accent">Elective</Badge>}
        </div>
        <CardTitle className="mt-1">
          <Link href={`/courses/${course.id}`} className="after:absolute after:inset-0 group-hover:text-primary">
            {course.title}
          </Link>
        </CardTitle>
      </CardHeader>
      <CardContent>
        <p className="line-clamp-3 text-sm text-muted-foreground">{course.description}</p>
      </CardContent>
      <CardFooter className="justify-between border-t pt-4 text-sm text-muted-foreground">
        <span>
          {course.credits} cr. · {course.lessonsCount} lesson{course.lessonsCount === 1 ? "" : "s"}
          {course.lessonsCount > 0 && ` · ${formatDuration(course.durationSeconds)}`}
        </span>
        <span className="flex items-center gap-3">
          <span className="flex items-center gap-1" title="Enrolled students">
            <Users aria-hidden className="size-4" />
            <span className="sr-only">Enrolled:</span>
            {course.enrolledCount}
          </span>
          <span className="flex items-center gap-1" title="Likes">
            <Heart aria-hidden className="size-4" />
            <span className="sr-only">Likes:</span>
            {course.likes}
          </span>
        </span>
      </CardFooter>
    </Card>
  );
}
