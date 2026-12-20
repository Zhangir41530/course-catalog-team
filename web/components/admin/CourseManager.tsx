"use client";

import { useState, useTransition, type FormEvent } from "react";
import Link from "next/link";
import { Pencil, Plus, Trash2, Video } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Field, describedBy, selectClass, textareaClass } from "@/components/ui/field";
import { deleteCourse, saveCourse, type CourseInput } from "@/app/admin/actions";
import { LEVELS, LEVEL_LABEL, formatDuration, type Course } from "@/lib/types";

const SLUG = /^[a-z0-9]+(-[a-z0-9]+)*$/;
const EMPTY: CourseInput = { id: "", title: "", description: "", credits: 3, level: "beginner", isElective: false };

function validate(c: CourseInput, isNew: boolean): Record<string, string> {
  const e: Record<string, string> = {};
  if (isNew && (!SLUG.test(c.id) || c.id.length > 64))
    e.id = "Lower-case letters, digits and single hyphens, up to 64 characters (web-basics)";
  if (c.title.trim().length < 3 || c.title.trim().length > 120) e.title = "The title must be 3 to 120 characters";
  if (c.description.length > 2000) e.description = "At most 2000 characters";
  if (!Number.isInteger(c.credits) || c.credits < 1 || c.credits > 60) e.credits = "A whole number from 1 to 60";
  return e;
}

export function CourseManager({ initialCourses }: { initialCourses: Course[] }) {
  const [courses, setCourses] = useState(initialCourses);
  const [editing, setEditing] = useState<{ value: CourseInput; isNew: boolean } | null>(null);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [confirmDelete, setConfirmDelete] = useState<string | null>(null);
  const [rowError, setRowError] = useState<{ id: string; message: string } | null>(null);
  const [saving, startSave] = useTransition();
  const [deleting, startDelete] = useTransition();

  function open(course: Course | null) {
    setErrors({});
    setFormError(null);
    setEditing(
      course
        ? {
            isNew: false,
            value: {
              id: course.id,
              title: course.title,
              description: course.description,
              credits: course.credits,
              level: course.level,
              isElective: course.isElective,
            },
          }
        : { isNew: true, value: EMPTY },
    );
  }

  function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (!editing) return;
    const value = { ...editing.value, title: editing.value.title.trim() };
    const clientErrors = validate(value, editing.isNew);
    setErrors(clientErrors);
    setFormError(null);
    if (Object.keys(clientErrors).length) return;
    startSave(async () => {
      const r = await saveCourse(value, editing.isNew);
      if (!r.ok) {
        setErrors(r.fields);
        setFormError(r.error ?? null);
        return;
      }
      setCourses((list) =>
        editing.isNew
          ? [...list, r.data].sort((a, b) => a.title.localeCompare(b.title))
          : list.map((c) => (c.id === r.data.id ? r.data : c)),
      );
      setEditing(null);
    });
  }

  function remove(id: string) {
    setRowError(null);
    startDelete(async () => {
      const r = await deleteCourse(id);
      setConfirmDelete(null);
      if (!r.ok) return setRowError({ id, message: r.error ?? "Could not delete the course" });
      setCourses((list) => list.filter((c) => c.id !== id));
    });
  }

  const set = (patch: Partial<CourseInput>) => setEditing((s) => (s ? { ...s, value: { ...s.value, ...patch } } : s));

  return (
    <div className="flex flex-col gap-6">
      {!editing && (
        <Button className="w-fit" onClick={() => open(null)}>
          <Plus aria-hidden /> New course
        </Button>
      )}

      {editing && (
        <form onSubmit={submit} noValidate className="grid gap-4 rounded-xl border bg-card p-6 sm:grid-cols-2">
          <h2 className="text-xl font-bold sm:col-span-2">{editing.isNew ? "New course" : `Edit “${editing.value.title}”`}</h2>
          <Field id="c-id" label="Id (part of the address, cannot be changed later)" error={errors.id}>
            <Input
              id="c-id"
              value={editing.value.id}
              disabled={!editing.isNew}
              onChange={(e) => set({ id: e.target.value })}
              autoComplete="off"
              required
              maxLength={64}
              aria-invalid={Boolean(errors.id)}
              aria-describedby={describedBy("c-id", errors.id)}
            />
          </Field>
          <Field id="c-title" label="Title" error={errors.title}>
            <Input
              id="c-title"
              value={editing.value.title}
              onChange={(e) => set({ title: e.target.value })}
              autoComplete="off"
              required
              minLength={3}
              maxLength={120}
              aria-invalid={Boolean(errors.title)}
              aria-describedby={describedBy("c-title", errors.title)}
            />
          </Field>
          <Field id="c-description" label="Description" error={errors.description} className="sm:col-span-2">
            <textarea
              id="c-description"
              value={editing.value.description}
              onChange={(e) => set({ description: e.target.value })}
              maxLength={2000}
              className={textareaClass}
              aria-invalid={Boolean(errors.description)}
              aria-describedby={describedBy("c-description", errors.description)}
            />
          </Field>
          <Field id="c-credits" label="Credits" error={errors.credits}>
            <Input
              id="c-credits"
              type="number"
              min={1}
              max={60}
              value={Number.isNaN(editing.value.credits) ? "" : editing.value.credits}
              onChange={(e) => set({ credits: e.target.valueAsNumber })}
              aria-invalid={Boolean(errors.credits)}
              aria-describedby={describedBy("c-credits", errors.credits)}
            />
          </Field>
          <Field id="c-level" label="Level" error={errors.level}>
            <select
              id="c-level"
              value={editing.value.level}
              onChange={(e) => set({ level: e.target.value })}
              className={selectClass}
            >
              {LEVELS.map((l) => (
                <option key={l} value={l}>
                  {LEVEL_LABEL[l]}
                </option>
              ))}
            </select>
          </Field>
          <label className="flex items-center gap-2 text-sm font-medium sm:col-span-2">
            <input
              type="checkbox"
              checked={editing.value.isElective}
              onChange={(e) => set({ isElective: e.target.checked })}
              className="size-4 accent-[var(--primary)]"
            />
            Elective course
          </label>
          {formError && (
            <p role="alert" className="text-sm text-destructive sm:col-span-2">
              {formError}
            </p>
          )}
          <div className="flex gap-2 sm:col-span-2">
            <Button type="submit" disabled={saving}>
              {saving ? "Saving…" : "Save"}
            </Button>
            <Button type="button" variant="ghost" disabled={saving} onClick={() => setEditing(null)}>
              Cancel
            </Button>
          </div>
        </form>
      )}

      {courses.length === 0 ? (
        <p className="rounded-xl border border-dashed p-8 text-muted-foreground">
          There are no courses yet. Press “New course” to add the first one.
        </p>
      ) : (
        <div className="overflow-x-auto rounded-xl border bg-card">
          <table className="w-full min-w-[42rem] text-left text-sm">
            <thead className="border-b bg-muted/60 text-muted-foreground">
              <tr>
                <th scope="col" className="px-4 py-3 font-medium">Course</th>
                <th scope="col" className="px-4 py-3 font-medium">Level</th>
                <th scope="col" className="px-4 py-3 font-medium">Lessons</th>
                <th scope="col" className="px-4 py-3 font-medium">Enrolled</th>
                <th scope="col" className="px-4 py-3 font-medium"><span className="sr-only">Actions</span></th>
              </tr>
            </thead>
            <tbody>
              {courses.map((c) => (
                <tr key={c.id} className="border-b last:border-0 align-top">
                  <td className="px-4 py-3">
                    <Link href={`/courses/${c.id}`} className="font-semibold hover:text-primary">
                      {c.title}
                    </Link>
                    <div className="text-xs text-muted-foreground">
                      {c.id} · {c.credits} credits{c.isElective ? " · elective" : ""}
                    </div>
                    {rowError?.id === c.id && (
                      <p role="alert" className="mt-1 text-sm text-destructive">
                        {rowError.message}
                      </p>
                    )}
                  </td>
                  <td className="px-4 py-3">{LEVEL_LABEL[c.level]}</td>
                  <td className="px-4 py-3">
                    {c.lessonsCount} · {formatDuration(c.durationSeconds)}
                  </td>
                  <td className="px-4 py-3">{c.enrolledCount}</td>
                  <td className="px-4 py-3">
                    <div className="flex flex-wrap justify-end gap-1">
                      <Button asChild size="sm" variant="ghost">
                        <Link href={`/admin/courses/${c.id}/lessons`}>
                          <Video aria-hidden /> Lessons
                        </Link>
                      </Button>
                      <Button size="sm" variant="ghost" onClick={() => open(c)} aria-label={`Edit ${c.title}`}>
                        <Pencil aria-hidden /> Edit
                      </Button>
                      {confirmDelete === c.id ? (
                        <>
                          <Button size="sm" variant="destructive" disabled={deleting} onClick={() => remove(c.id)}>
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
                          onClick={() => setConfirmDelete(c.id)}
                          aria-label={`Delete ${c.title}`}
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
    </div>
  );
}
