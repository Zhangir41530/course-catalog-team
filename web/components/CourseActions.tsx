"use client";

import { useState, useTransition } from "react";
import { Heart, Users, Wifi, WifiOff } from "lucide-react";
import { Button } from "@/components/ui/button";
import { cancelEnrollment, enroll, likeCourse } from "@/app/courses/[id]/actions";
import { useLiveCourse, type LiveCounts } from "@/lib/use-live-course";

type Props = {
  courseId: string;
  initialLikes: number;
  initialEnrolled: number;
  initialEnrollmentId: number | null;
  signedIn: boolean;
  canEnroll: boolean;
};

// "use client": buttons that change the numbers without reloading the page.
// The work itself happens in Server Actions; a guest is redirected to /login?next=…
export function CourseActions(props: Props) {
  const { courseId } = props;
  const [likes, setLikes] = useState(props.initialLikes);
  const [enrolled, setEnrolled] = useState(props.initialEnrolled);
  const [enrollmentId, setEnrollmentId] = useState(props.initialEnrollmentId);
  const [confirming, setConfirming] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [liking, startLike] = useTransition();
  const [saving, startSave] = useTransition();
  const live = useLiveCourse(courseId, props.signedIn, (c: LiveCounts) => {
    if (c.likes !== undefined) setLikes(c.likes);
    if (c.enrolled !== undefined) setEnrolled(c.enrolled);
  });

  function onLike() {
    setError(null);
    startLike(async () => {
      const r = await likeCourse(courseId);
      if (r.ok) setLikes(r.likes);
      else setError(r.error);
    });
  }

  function onEnroll() {
    setError(null);
    setNotice(null);
    startSave(async () => {
      const r = await enroll(courseId);
      if (!r.ok) return setError(r.error);
      setEnrollmentId(r.enrollmentId);
      if (r.enrolledCount !== null) setEnrolled(r.enrolledCount);
      setNotice("You are enrolled. The course is now in My courses.");
    });
  }

  function onCancel() {
    if (enrollmentId === null) return;
    setError(null);
    setNotice(null);
    startSave(async () => {
      const r = await cancelEnrollment(enrollmentId, courseId);
      setConfirming(false);
      if (!r.ok) return setError(r.error);
      setEnrollmentId(null);
      if (r.enrolledCount !== null) setEnrolled(r.enrolledCount);
      setNotice("Your enrollment is cancelled.");
    });
  }

  return (
    <aside className="flex h-fit flex-col gap-5 rounded-xl border bg-card p-6 lg:sticky lg:top-24">
      {live !== "off" && (
        <p
          aria-live="polite"
          className={`flex items-center gap-1.5 text-xs font-medium ${live === "online" ? "text-success" : "text-muted-foreground"}`}
        >
          {live === "online" ? <Wifi aria-hidden className="size-3.5" /> : <WifiOff aria-hidden className="size-3.5" />}
          {live === "online" ? "online" : live === "connecting" ? "connecting…" : "reconnecting…"}
        </p>
      )}
      <dl className="grid grid-cols-2 gap-3 text-center" aria-live="polite">
        <div className="rounded-lg bg-muted p-3">
          <dt className="flex items-center justify-center gap-1 text-xs text-muted-foreground">
            <Users aria-hidden className="size-3.5" /> Enrolled
          </dt>
          <dd className="text-2xl font-bold">{enrolled}</dd>
        </div>
        <div className="rounded-lg bg-muted p-3">
          <dt className="flex items-center justify-center gap-1 text-xs text-muted-foreground">
            <Heart aria-hidden className="size-3.5" /> Likes
          </dt>
          <dd className="text-2xl font-bold">{likes}</dd>
        </div>
      </dl>

      <Button variant="outline" onClick={onLike} disabled={liking} aria-label={`Like this course, ${likes} likes`}>
        <Heart aria-hidden className="text-destructive" /> {liking ? "Liking…" : "Like"}
      </Button>

      {props.canEnroll &&
        (enrollmentId === null ? (
          <Button onClick={onEnroll} disabled={saving}>
            {saving ? "Enrolling…" : "Enroll"}
          </Button>
        ) : confirming ? (
          <div className="flex flex-col gap-2 rounded-lg border p-3">
            <p className="text-sm">Cancel your enrollment? Your progress is kept.</p>
            <div className="flex gap-2">
              <Button variant="destructive" size="sm" onClick={onCancel} disabled={saving}>
                {saving ? "Cancelling…" : "Yes, cancel"}
              </Button>
              <Button variant="ghost" size="sm" onClick={() => setConfirming(false)} disabled={saving}>
                Keep it
              </Button>
            </div>
          </div>
        ) : (
          <Button variant="outline" onClick={() => setConfirming(true)}>
            Cancel enrollment
          </Button>
        ))}

      {!props.signedIn && (
        <p className="text-sm text-muted-foreground">Sign in to like the course and enroll.</p>
      )}
      {!props.canEnroll && (
        <p className="text-sm text-muted-foreground">Administrators do not enroll in courses.</p>
      )}
      {notice && (
        <p role="status" className="text-sm text-success">
          {notice}
        </p>
      )}
      {error && (
        <p role="alert" className="text-sm text-destructive">
          {error}
        </p>
      )}
    </aside>
  );
}
