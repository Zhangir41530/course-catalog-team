import Link from "next/link";
import { ShieldAlert } from "lucide-react";
import { Button } from "@/components/ui/button";

export function Forbidden() {
  return (
    <div role="alert" className="mx-auto flex max-w-lg flex-col items-start gap-4 rounded-xl border bg-card p-8">
      <ShieldAlert aria-hidden className="size-8 text-destructive" />
      <h1 className="text-2xl font-bold">Insufficient permissions</h1>
      <p className="text-muted-foreground">This page is for administrators. Your account is a student account.</p>
      <Button asChild variant="outline">
        <Link href="/my-courses">Go to My courses</Link>
      </Button>
    </div>
  );
}
