import type { Metadata } from "next";
import Link from "next/link";
import { RegisterForm } from "@/components/RegisterForm";
import { safeNext } from "@/lib/safe-next";

export const metadata: Metadata = { title: "Create an account" };

export default async function RegisterPage({ searchParams }: { searchParams: Promise<{ next?: string }> }) {
  const { next } = await searchParams;
  const target = safeNext(next);
  return (
    <div className="mx-auto flex w-full max-w-md flex-col gap-6 rounded-xl border bg-card p-8">
      <div>
        <h1 className="text-3xl font-bold">Create an account</h1>
        <p className="mt-1 text-muted-foreground">Enroll in courses and keep track of your progress.</p>
      </div>
      <RegisterForm next={target} />
      <p className="text-sm text-muted-foreground">
        Already have an account?{" "}
        <Link href={`/login?next=${encodeURIComponent(target)}`} className="font-semibold text-primary hover:underline">
          Sign in
        </Link>
      </p>
    </div>
  );
}
