"use client";

import { useState, useTransition } from "react";
import { useRouter } from "next/navigation";
import { Lock } from "lucide-react";
import { Button } from "@/components/ui/button";
import { enroll } from "@/app/courses/[id]/actions";

// The lesson page for a student without enrollment (VID-07): offer to enroll.
export function EnrollPrompt({ courseId, canEnroll }: { courseId: string; canEnroll: boolean }) {
  const [error, setError] = useState<string | null>(null);
  const [pending, start] = useTransition();
  const router = useRouter();
  return (
    <div className="flex flex-col items-start gap-3 rounded-xl border border-dashed bg-card p-8">
      <Lock aria-hidden className="size-8 text-muted-foreground" />
      <p className="text-lg font-semibold">This lesson is open to enrolled students.</p>
      {canEnroll ? (
        <>
          <p className="text-sm text-muted-foreground">Enroll in the course to watch it and track your progress.</p>
          <Button
            disabled={pending}
            onClick={() =>
              start(async () => {
                setError(null);
                const r = await enroll(courseId);
                if (r.ok) router.refresh();
                else setError(r.error);
              })
            }
          >
            {pending ? "Enrolling…" : "Enroll"}
          </Button>
        </>
      ) : (
        <p className="text-sm text-muted-foreground">Administrators open every lesson from the admin panel.</p>
      )}
      {error && (
        <p role="alert" className="text-sm text-destructive">
          {error}
        </p>
      )}
    </div>
  );
}
