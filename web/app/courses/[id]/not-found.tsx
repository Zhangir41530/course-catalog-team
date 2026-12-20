import Link from "next/link";
import { Button } from "@/components/ui/button";

export default function CourseNotFound() {
  return (
    <div className="mx-auto flex max-w-lg flex-col items-start gap-4">
      <h1 className="text-3xl font-bold">There is no such course</h1>
      <p className="text-muted-foreground">It may have been removed, or the address has a typo.</p>
      <Button asChild>
        <Link href="/courses">See all courses</Link>
      </Button>
    </div>
  );
}
