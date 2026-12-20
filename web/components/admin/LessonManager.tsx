"use client";

import { useRef, useState, useTransition, type FormEvent } from "react";
import { Eye, Pencil, Plus, Trash2, Upload } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Field, describedBy, textareaClass } from "@/components/ui/field";
import { deleteLesson, saveLesson, type LessonInput } from "@/app/admin/actions";
import { formatBytes, formatClock, type LessonAdmin, type Problem } from "@/lib/types";

type Draft = {
  id: number | null;
  title: string;
  description: string;
  minutes: string;
  seconds: string;
  position: string;
  isPreview: boolean;
};

const EMPTY: Draft = { id: null, title: "", description: "", minutes: "5", seconds: "0", position: "", isPreview: false };
const ACCEPT = "video/mp4,video/webm,.mp4,.webm";

type UploadState = { lessonId: number; percent: number } | null;

/** PUT the file to our own Route Handler, which streams it on to the API. */
function uploadFile(lessonId: number, file: File, onProgress: (p: number) => void): Promise<{ ok: boolean; status: number; body: unknown }> {
  return new Promise((resolve) => {
    const xhr = new XMLHttpRequest();
    xhr.open("PUT", `/api/lessons/${lessonId}/video`);
    xhr.setRequestHeader("Content-Type", "application/octet-stream");
    xhr.upload.onprogress = (e) => e.lengthComputable && onProgress(Math.round((e.loaded / e.total) * 100));
    xhr.onload = () => {
      let body: unknown = null;
      try {
        body = JSON.parse(xhr.responseText);
      } catch {
        /* not JSON: keep null */
      }
      resolve({ ok: xhr.status >= 200 && xhr.status < 300, status: xhr.status, body });
    };
    xhr.onerror = () => resolve({ ok: false, status: 0, body: null });
    xhr.send(file);
  });
}

function uploadError(status: number, body: unknown, maxMb: number): string {
  if (status === 413) return `The file is larger than ${maxMb} MB.`;
  if (status === 415) return "Only MP4 and WebM files can be uploaded.";
  if (status === 0) return "The connection dropped. Try again.";
  return (body as Problem | null)?.detail ?? `The upload failed (${status}).`;
}

export function LessonManager({ courseId, initialLessons, maxMb }: { courseId: string; initialLessons: LessonAdmin[]; maxMb: number }) {
  const [lessons, setLessons] = useState(initialLessons);
  const [draft, setDraft] = useState<Draft | null>(null);
  const [file, setFile] = useState<File | null>(null);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [upload, setUpload] = useState<UploadState>(null);
  const [rowError, setRowError] = useState<{ id: number; message: string } | null>(null);
  const [confirmDelete, setConfirmDelete] = useState<number | null>(null);
  const [saving, startSave] = useTransition();
  const [deleting, startDelete] = useTransition();
  const rowFile = useRef<HTMLInputElement>(null);
  const [rowTarget, setRowTarget] = useState<number | null>(null);
  const busy = saving || upload !== null;

  const replace = (l: LessonAdmin) =>
    setLessons((list) =>
      (list.some((x) => x.id === l.id) ? list.map((x) => (x.id === l.id ? l : x)) : [...list, l]).sort(
        (a, b) => a.position - b.position || a.id - b.id,
      ),
    );

  function checkFile(f: File | null): string | null {
    if (!f) return null;
    if (f.size > maxMb * 1024 * 1024) return `The file is larger than ${maxMb} MB.`;
    if (!/\.(mp4|webm)$/i.test(f.name)) return "Choose an .mp4 or .webm file.";
    return null;
  }

  async function sendVideo(lessonId: number, f: File): Promise<string | null> {
    setUpload({ lessonId, percent: 0 });
    const r = await uploadFile(lessonId, f, (percent) => setUpload({ lessonId, percent }));
    setUpload(null);
    if (!r.ok) return uploadError(r.status, r.body, maxMb);
    replace(r.body as LessonAdmin);
    return null;
  }

  function open(l: LessonAdmin | null) {
    setErrors({});
    setFormError(null);
    setFile(null);
    setDraft(
      l
        ? {
            id: l.id,
            title: l.title,
            description: l.description,
            minutes: String(Math.floor(l.durationSeconds / 60)),
            seconds: String(l.durationSeconds % 60),
            position: String(l.position),
            isPreview: l.isPreview,
          }
        : EMPTY,
    );
  }

  function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (!draft) return;
    const minutes = Number(draft.minutes || "0");
    const seconds = Number(draft.seconds || "0");
    const duration = minutes * 60 + seconds;
    const position = draft.position.trim() === "" ? null : Number(draft.position);
    const fieldErrors: Record<string, string> = {};
    if (draft.title.trim().length < 3 || draft.title.trim().length > 120) fieldErrors.title = "The title must be 3 to 120 characters";
    if (draft.description.length > 2000) fieldErrors.description = "At most 2000 characters";
    if (!Number.isInteger(minutes) || !Number.isInteger(seconds) || seconds < 0 || seconds > 59 || minutes < 0)
      fieldErrors.durationSeconds = "Whole minutes, and seconds from 0 to 59";
    else if (duration < 1 || duration > 21600) fieldErrors.durationSeconds = "From 1 second to 6 hours";
    if (position !== null && (!Number.isInteger(position) || position < 1)) fieldErrors.position = "A whole number from 1";
    const fileError = checkFile(file);
    if (fileError) fieldErrors.file = fileError;
    setErrors(fieldErrors);
    setFormError(null);
    if (Object.keys(fieldErrors).length) return;

    const input: LessonInput = {
      title: draft.title.trim(),
      description: draft.description,
      durationSeconds: duration,
      position,
      isPreview: draft.isPreview,
    };
    startSave(async () => {
      const r = await saveLesson(courseId, draft.id, input);
      if (!r.ok) {
        setErrors(r.fields);
        setFormError(r.error ?? null);
        return;
      }
      replace(r.data);
      if (file) {
        // the video goes in a second request; on a refusal the lesson stays a draft
        const problem = await sendVideo(r.data.id, file);
        if (problem) {
          setDraft({ ...draft, id: r.data.id });
          setErrors({ file: `${problem} The lesson is saved as a draft.` });
          return;
        }
      }
      setDraft(null);
      setFile(null);
    });
  }

  async function onRowFile(f: File | null) {
    const lessonId = rowTarget;
    if (rowFile.current) rowFile.current.value = "";
    if (!f || lessonId === null) return;
    setRowError(null);
    const problem = checkFile(f) ?? (await sendVideo(lessonId, f));
    if (problem) setRowError({ id: lessonId, message: problem });
  }

  function remove(id: number) {
    setRowError(null);
    startDelete(async () => {
      const r = await deleteLesson(courseId, id);
      setConfirmDelete(null);
      if (!r.ok) return setRowError({ id, message: r.error ?? "Could not delete the lesson" });
      setLessons((list) => list.filter((l) => l.id !== id));
    });
  }

  const set = (patch: Partial<Draft>) => setDraft((d) => (d ? { ...d, ...patch } : d));

  return (
    <div className="flex flex-col gap-6">
      {/* one hidden file input for "Upload video" / "Replace video" in the table */}
      <input
        ref={rowFile}
        type="file"
        accept={ACCEPT}
        className="sr-only"
        tabIndex={-1}
        aria-hidden
        onChange={(e) => onRowFile(e.target.files?.[0] ?? null)}
      />

      {!draft && (
        <Button className="w-fit" onClick={() => open(null)} disabled={busy}>
          <Plus aria-hidden /> New lesson
        </Button>
      )}

      {draft && (
        <form onSubmit={submit} noValidate className="grid gap-4 rounded-xl border bg-card p-6 sm:grid-cols-2">
          <h2 className="text-xl font-bold sm:col-span-2">{draft.id === null ? "New lesson" : "Edit lesson"}</h2>
          <Field id="l-title" label="Title" error={errors.title} className="sm:col-span-2">
            <Input
              id="l-title"
              value={draft.title}
              onChange={(e) => set({ title: e.target.value })}
              autoComplete="off"
              required
              minLength={3}
              maxLength={120}
              aria-invalid={Boolean(errors.title)}
              aria-describedby={describedBy("l-title", errors.title)}
            />
          </Field>
          <Field id="l-description" label="Description" error={errors.description} className="sm:col-span-2">
            <textarea
              id="l-description"
              value={draft.description}
              onChange={(e) => set({ description: e.target.value })}
              maxLength={2000}
              className={textareaClass}
              aria-invalid={Boolean(errors.description)}
              aria-describedby={describedBy("l-description", errors.description)}
            />
          </Field>
          <fieldset className="flex flex-col gap-1.5">
            <legend className="mb-1.5 text-sm font-medium">Duration</legend>
            <div className="flex items-center gap-2">
              <label htmlFor="l-min" className="sr-only">Minutes</label>
              <Input
                id="l-min"
                type="number"
                min={0}
                max={360}
                value={draft.minutes}
                onChange={(e) => set({ minutes: e.target.value })}
                className="w-24"
                aria-invalid={Boolean(errors.durationSeconds)}
                aria-describedby={errors.durationSeconds ? "l-duration-error" : undefined}
              />
              <span aria-hidden>min</span>
              <label htmlFor="l-sec" className="sr-only">Seconds</label>
              <Input
                id="l-sec"
                type="number"
                min={0}
                max={59}
                value={draft.seconds}
                onChange={(e) => set({ seconds: e.target.value })}
                className="w-24"
                aria-invalid={Boolean(errors.durationSeconds)}
              />
              <span aria-hidden>s</span>
            </div>
            {errors.durationSeconds && (
              <p id="l-duration-error" role="alert" className="text-sm text-destructive">
                {errors.durationSeconds}
              </p>
            )}
          </fieldset>
          <Field id="l-position" label="Order (empty: last)" error={errors.position}>
            <Input
              id="l-position"
              type="number"
              min={1}
              value={draft.position}
              onChange={(e) => set({ position: e.target.value })}
              aria-invalid={Boolean(errors.position)}
              aria-describedby={describedBy("l-position", errors.position)}
            />
          </Field>
          <label className="flex items-center gap-2 text-sm font-medium sm:col-span-2">
            <input
              type="checkbox"
              checked={draft.isPreview}
              onChange={(e) => set({ isPreview: e.target.checked })}
              className="size-4 accent-[var(--primary)]"
            />
            Preview: anyone signed in can watch it without enrolling
          </label>
          <Field
            id="l-file"
            label={draft.id === null ? "Video file (optional, can be added later)" : "New video file (optional)"}
            error={errors.file}
            hint={`MP4 or WebM, up to ${maxMb} MB. The video is uploaded after the lesson is saved.`}
            className="sm:col-span-2"
          >
            <input
              id="l-file"
              type="file"
              accept={ACCEPT}
              onChange={(e) => setFile(e.target.files?.[0] ?? null)}
              className="text-sm file:mr-3 file:rounded-full file:border-0 file:bg-secondary file:px-4 file:py-2 file:font-semibold"
              aria-invalid={Boolean(errors.file)}
              aria-describedby={describedBy("l-file", errors.file, "hint")}
            />
          </Field>
          {upload && (
            <div className="sm:col-span-2" role="status" aria-live="polite">
              <p className="mb-1 text-sm">Uploading the video… {upload.percent}%</p>
              <div className="h-2 overflow-hidden rounded-full bg-muted">
                <div className="h-full bg-primary transition-all" style={{ width: `${upload.percent}%` }} />
              </div>
            </div>
          )}
          {formError && (
            <p role="alert" className="text-sm text-destructive sm:col-span-2">
              {formError}
            </p>
          )}
          <div className="flex gap-2 sm:col-span-2">
            <Button type="submit" disabled={busy}>
              {saving || upload ? "Saving…" : "Save"}
            </Button>
            <Button type="button" variant="ghost" disabled={busy} onClick={() => setDraft(null)}>
              Cancel
            </Button>
          </div>
        </form>
      )}

      {lessons.length === 0 ? (
        <p className="rounded-xl border border-dashed p-8 text-muted-foreground">
          This course has no lessons yet. Press “New lesson” to add the first one.
        </p>
      ) : (
        <div className="overflow-x-auto rounded-xl border bg-card">
          <table className="w-full min-w-[44rem] text-left text-sm">
            <thead className="border-b bg-muted/60 text-muted-foreground">
              <tr>
                <th scope="col" className="px-4 py-3 font-medium">#</th>
                <th scope="col" className="px-4 py-3 font-medium">Lesson</th>
                <th scope="col" className="px-4 py-3 font-medium">Duration</th>
                <th scope="col" className="px-4 py-3 font-medium">Video</th>
                <th scope="col" className="px-4 py-3 font-medium"><span className="sr-only">Actions</span></th>
              </tr>
            </thead>
            <tbody>
              {lessons.map((l) => (
                <tr key={l.id} className="border-b align-top last:border-0">
                  <td className="px-4 py-3">{l.position}</td>
                  <td className="px-4 py-3">
                    <div className="flex flex-wrap items-center gap-2 font-semibold">
                      {l.title}
                      {l.isPreview && (
                        <Badge variant="accent">
                          <Eye aria-hidden className="size-3" /> Preview
                        </Badge>
                      )}
                    </div>
                    {rowError?.id === l.id && (
                      <p role="alert" className="mt-1 text-sm text-destructive">
                        {rowError.message}
                      </p>
                    )}
                    {upload?.lessonId === l.id && !draft && (
                      <p role="status" className="mt-1 text-sm text-muted-foreground">
                        Uploading… {upload.percent}%
                      </p>
                    )}
                  </td>
                  <td className="px-4 py-3">{formatClock(l.durationSeconds)}</td>
                  <td className="px-4 py-3">
                    {l.hasVideo ? (
                      <span>
                        {l.videoType?.toUpperCase()} · {formatBytes(l.videoSize ?? 0)}
                      </span>
                    ) : (
                      <Badge variant="outline">No video (draft)</Badge>
                    )}
                  </td>
                  <td className="px-4 py-3">
                    <div className="flex flex-wrap justify-end gap-1">
                      <Button
                        size="sm"
                        variant={l.hasVideo ? "ghost" : "accent"}
                        disabled={busy}
                        onClick={() => {
                          setRowTarget(l.id);
                          rowFile.current?.click();
                        }}
                      >
                        <Upload aria-hidden /> {l.hasVideo ? "Replace video" : "Upload video"}
                      </Button>
                      <Button size="sm" variant="ghost" disabled={busy} onClick={() => open(l)} aria-label={`Edit ${l.title}`}>
                        <Pencil aria-hidden /> Edit
                      </Button>
                      {confirmDelete === l.id ? (
                        <>
                          <Button size="sm" variant="destructive" disabled={deleting} onClick={() => remove(l.id)}>
                            {deleting ? "Deleting…" : "Delete for good"}
                          </Button>
                          <Button size="sm" variant="ghost" disabled={deleting} onClick={() => setConfirmDelete(null)}>
                            Keep
                          </Button>
                        </>
                      ) : (
                        <Button
                          size="sm"
                          variant="ghost"
                          className="text-destructive"
                          disabled={busy}
                          onClick={() => setConfirmDelete(l.id)}
                          aria-label={`Delete ${l.title}`}
                        >
                          <Trash2 aria-hidden /> Delete
                        </Button>
                      )}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <p className="text-xs text-muted-foreground">Formats: MP4 or WebM. Maximum size: {maxMb} MB.</p>
    </div>
  );
}
