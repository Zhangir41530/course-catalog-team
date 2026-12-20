import Link from "next/link";
import { Button } from "@/components/ui/button";

export default function NotFound() {
  return (
    <div className="mx-auto flex max-w-lg flex-col items-start gap-4">
      <p className="text-sm font-semibold uppercase tracking-wider text-primary">404</p>
      <h1 className="text-3xl font-bold">This page does not exist</h1>
      <p className="text-muted-foreground">The link may be old, or the course was removed from the catalog.</p>
      <Button asChild>
        <Link href="/courses">Back to the catalog</Link>
      </Button>
    </div>
  );
}
