"use client";

import { useState, useTransition } from "react";
import { Star } from "lucide-react";
import { Button } from "@/components/ui/button";
import { setFavorite } from "@/app/courses/[id]/actions";

// Extra feature "Favorites": a toggle on the course page, the list is on /favorites.
export function FavoriteButton({ courseId, initial }: { courseId: string; initial: boolean }) {
  const [on, setOn] = useState(initial);
  const [error, setError] = useState<string | null>(null);
  const [pending, start] = useTransition();
  return (
    <div className="flex flex-col gap-1">
      <Button
        variant="outline"
        aria-pressed={on}
        disabled={pending}
        onClick={() =>
          start(async () => {
            setError(null);
            const r = await setFavorite(courseId, !on);
            if (r.ok) setOn(r.favorite);
            else setError(r.error);
          })
        }
      >
        <Star aria-hidden className={on ? "fill-accent text-accent" : ""} />
        {on ? "In favorites" : "Add to favorites"}
      </Button>
      {error && (
        <p role="alert" className="text-sm text-destructive">
          {error}
        </p>
      )}
    </div>
  );
}
