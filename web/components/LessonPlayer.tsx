"use client";

import { useRef, useState } from "react";
import { savePosition } from "@/app/courses/[id]/lessons/[lessonId]/actions";

const SAVE_EVERY_S = 15;

// "use client": the player. The address is our own Route Handler (VID-04), so
// neither the API address nor the JWT reaches the browser; seeking works through Range.
export function LessonPlayer({
  lessonId,
  title,
  startAt,
  trackPosition,
}: {
  lessonId: number;
  title: string;
  startAt: number;
  trackPosition: boolean;
}) {
  const [error, setError] = useState<string | null>(null);
  const lastSaved = useRef(startAt);

  function save(video: HTMLVideoElement, force: boolean) {
    if (!trackPosition) return;
    const t = Math.floor(video.currentTime);
    if (!force && Math.abs(t - lastSaved.current) < SAVE_EVERY_S) return;
    lastSaved.current = t;
    void savePosition(lessonId, t);
  }

  return (
    <div className="flex flex-col gap-2">
      <video
        key={lessonId}
        controls
        preload="metadata"
        src={`/api/lessons/${lessonId}/video`}
        aria-label={`Video: ${title}`}
        className="aspect-video w-full rounded-xl bg-black"
        onLoadedMetadata={(e) => {
          const v = e.currentTarget;
          // resume where the student stopped, unless that was the very end
          if (startAt > 0 && startAt < v.duration - 3) v.currentTime = startAt;
        }}
        onTimeUpdate={(e) => save(e.currentTarget, false)}
        onPause={(e) => save(e.currentTarget, true)}
        onError={() => setError("The video could not be loaded. Try reloading the page.")}
      />
      {error && (
        <p role="alert" className="text-sm text-destructive">
          {error}
        </p>
      )}
    </div>
  );
}
