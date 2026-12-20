"use client";

import { useState, useTransition } from "react";
import { CheckCircle2, Circle } from "lucide-react";
import { Button } from "@/components/ui/button";
import { setCompleted } from "@/app/courses/[id]/lessons/[lessonId]/actions";

export function CompletedToggle({ courseId, lessonId, initial }: { courseId: string; lessonId: number; initial: boolean }) {
  const [done, setDone] = useState(initial);
  const [percent, setPercent] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [pending, start] = useTransition();
  return (
    <div className="flex flex-wrap items-center gap-3">
      <Button
        variant={done ? "default" : "outline"}
        aria-pressed={done}
        disabled={pending}
        onClick={() =>
          start(async () => {
            setError(null);
            const r = await setCompleted(courseId, lessonId, !done);
            if (!r.ok) return setError(r.error);
            setDone(r.completed);
            setPercent(r.percent);
          })
        }
      >
        {done ? <CheckCircle2 aria-hidden /> : <Circle aria-hidden />}
        {pending ? "Saving…" : done ? "Completed" : "Mark as completed"}
      </Button>
      {percent !== null && (
        <span role="status" className="text-sm text-muted-foreground">
          Course progress: {percent}%
        </span>
      )}
      {error && (
        <p role="alert" className="text-sm text-destructive">
          {error}
        </p>
      )}
    </div>
  );
}
