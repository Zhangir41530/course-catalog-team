"use client";

import Link from "next/link";
import { useState, useTransition, type FormEvent, type ReactNode } from "react";
import { Loader2, MessageCircleQuestion, Search, Sparkles } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { ask, recommend, search, type Hit, type Recommendation } from "@/app/assistant/actions";

// "use client": three forms. Each request starts on the button or Enter, never on
// every keystroke (UI-05); the button is disabled and a spinner shows while it runs.

function Panel({ icon, title, hint, children }: { icon: ReactNode; title: string; hint: string; children: ReactNode }) {
  return (
    <section className="flex flex-col gap-4 rounded-xl border bg-card p-5 sm:p-6">
      <header className="flex flex-col gap-1">
        <h2 className="flex items-center gap-2 text-lg font-bold">
          {icon} {title}
        </h2>
        <p className="text-sm text-muted-foreground">{hint}</p>
      </header>
      {children}
    </section>
  );
}

function Busy({ pending, label, busyLabel }: { pending: boolean; label: string; busyLabel: string }) {
  return (
    <Button type="submit" disabled={pending} className="shrink-0">
      {pending && <Loader2 aria-hidden className="animate-spin" />}
      {pending ? busyLabel : label}
    </Button>
  );
}

function ErrorText({ text }: { text: string | null }) {
  return text ? (
    <p role="alert" className="text-sm text-destructive">
      {text}
    </p>
  ) : null;
}

function CourseLink({ id, title }: { id: string; title: string }) {
  return (
    <Link href={`/courses/${id}`} className="font-semibold text-primary hover:underline">
      {title}
    </Link>
  );
}

function RecommendPanel() {
  const [text, setText] = useState("");
  const [items, setItems] = useState<Recommendation[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [pending, start] = useTransition();
  function submit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    start(async () => {
      const r = await recommend(text.trim());
      if (r.ok) setItems(r.data.recommendations);
      else setError(r.error);
    });
  }
  return (
    <Panel
      icon={<Sparkles aria-hidden className="size-5 text-accent-foreground" />}
      title="Recommendations"
      hint="Tell us what you want to learn. Courses you are already enrolled in are left out."
    >
      <form onSubmit={submit} className="flex flex-col gap-3">
        <Label htmlFor="interests">Your interests</Label>
        <textarea
          id="interests"
          value={text}
          onChange={(e) => setText(e.target.value)}
          minLength={3}
          maxLength={500}
          required
          rows={3}
          placeholder="For example: I want to build web apps and understand databases"
          className="rounded-lg border border-input bg-card px-3.5 py-2.5 text-base"
        />
        <div className="flex items-center justify-between gap-3">
          <span className="text-xs text-muted-foreground">{text.length} / 500</span>
          <Busy pending={pending} label="Recommend" busyLabel="Thinking…" />
        </div>
      </form>
      <ErrorText text={error} />
      {items && items.length === 0 && (
        <p className="text-sm text-muted-foreground">You are already enrolled in every course. Nice work!</p>
      )}
      {items && items.length > 0 && (
        <ol className="flex flex-col gap-3" aria-live="polite">
          {items.map((r) => (
            <li key={r.courseId} className="rounded-lg bg-muted p-3">
              <CourseLink id={r.courseId} title={r.title} />
              {/* plain text from the model: React escapes it (SEC-05) */}
              <p className="text-sm text-muted-foreground">{r.reason}</p>
            </li>
          ))}
        </ol>
      )}
    </Panel>
  );
}

function SearchPanel() {
  const [q, setQ] = useState("");
  const [hits, setHits] = useState<Hit[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [pending, start] = useTransition();
  function submit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    start(async () => {
      const r = await search(q.trim());
      if (r.ok) setHits(r.data);
      else setError(r.error);
    });
  }
  return (
    <Panel
      icon={<Search aria-hidden className="size-5 text-primary" />}
      title="Search by meaning"
      hint="Finds courses about the same thing, even when the words differ."
    >
      <form onSubmit={submit} className="flex flex-col gap-2 sm:flex-row sm:items-end">
        <div className="flex flex-1 flex-col gap-2">
          <Label htmlFor="q">What are you looking for?</Label>
          <Input id="q" type="search" value={q} onChange={(e) => setQ(e.target.value)} minLength={2} maxLength={200} required />
        </div>
        <Busy pending={pending} label="Search" busyLabel="Searching…" />
      </form>
      <ErrorText text={error} />
      {hits && hits.length === 0 && (
        <p className="text-sm text-muted-foreground">Nothing close enough. Try other words, or browse the catalog.</p>
      )}
      {hits && hits.length > 0 && (
        <ul className="flex flex-col gap-2" aria-live="polite">
          {hits.map((h) => (
            <li key={h.courseId} className="flex items-center justify-between gap-3 rounded-lg bg-muted px-3 py-2">
              <CourseLink id={h.courseId} title={h.title} />
              <span className="text-xs tabular-nums text-muted-foreground">match {Math.round(h.score * 100)}%</span>
            </li>
          ))}
        </ul>
      )}
    </Panel>
  );
}

function AskPanel() {
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState<{ answer: string; sources: Hit[] } | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [pending, start] = useTransition();
  function submit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    start(async () => {
      const r = await ask(question.trim());
      if (r.ok) setAnswer(r.data);
      else setError(r.error);
    });
  }
  return (
    <Panel
      icon={<MessageCircleQuestion aria-hidden className="size-5 text-primary" />}
      title="Ask about the catalog"
      hint="The answer comes only from our courses, with links to them."
    >
      <form onSubmit={submit} className="flex flex-col gap-2 sm:flex-row sm:items-end">
        <div className="flex flex-1 flex-col gap-2">
          <Label htmlFor="question">Your question</Label>
          <Input
            id="question"
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            minLength={3}
            maxLength={500}
            required
            placeholder="Which course explains how APIs work?"
          />
        </div>
        <Busy pending={pending} label="Ask" busyLabel="Answering…" />
      </form>
      <ErrorText text={error} />
      {answer && (
        <div className="flex flex-col gap-3" aria-live="polite">
          <p className="whitespace-pre-line">{answer.answer}</p>
          {answer.sources.length > 0 && (
            <div className="flex flex-col gap-1">
              <span className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">Sources</span>
              <ul className="flex flex-wrap gap-2">
                {answer.sources.map((s) => (
                  <li key={s.courseId} className="rounded-full border px-3 py-1 text-sm">
                    <CourseLink id={s.courseId} title={s.title} />
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}
    </Panel>
  );
}

export function AssistantPanels() {
  return (
    <div className="grid gap-5 lg:grid-cols-2">
      <div className="lg:row-span-2">
        <RecommendPanel />
      </div>
      <SearchPanel />
      <AskPanel />
    </div>
  );
}
