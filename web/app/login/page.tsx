import type { Metadata } from "next";
import Link from "next/link";
import { LoginForm } from "@/components/LoginForm";
import { safeNext } from "@/lib/safe-next";

export const metadata: Metadata = { title: "Sign in" };

export default async function LoginPage({
  searchParams,
}: {
  searchParams: Promise<{ next?: string; reason?: string }>;
}) {
  const { next, reason } = await searchParams;
  const target = safeNext(next);
  return (
    <div className="mx-auto flex w-full max-w-md flex-col gap-6 rounded-xl border bg-card p-8">
      <div>
        <h1 className="text-3xl font-bold">Sign in</h1>
        <p className="mt-1 text-muted-foreground">Welcome back to Studium.</p>
      </div>
      {reason === "expired" && (
        <p role="alert" className="rounded-lg bg-accent/30 px-4 py-3 text-sm font-medium text-accent-foreground">
          Session expired. Please sign in again.
        </p>
      )}
      {reason !== "expired" && next && (
        <p role="status" className="rounded-lg bg-secondary px-4 py-3 text-sm">
          Sign in to continue.
        </p>
      )}
      <LoginForm next={target} />
      <p className="text-sm text-muted-foreground">
        No account yet?{" "}
        <Link href={`/register?next=${encodeURIComponent(target)}`} className="font-semibold text-primary hover:underline">
          Create one
        </Link>
      </p>
    </div>
  );
}
