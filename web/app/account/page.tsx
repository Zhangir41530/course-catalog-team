import type { Metadata } from "next";
import { Button } from "@/components/ui/button";
import { verifySession } from "@/lib/dal";
import { logout } from "./actions";

export const metadata: Metadata = { title: "Account" };

export default async function AccountPage() {
  const user = await verifySession();
  return (
    <div className="mx-auto flex w-full max-w-xl flex-col gap-6">
      <h1 className="text-3xl font-bold">Your account</h1>
      <dl className="grid gap-4 rounded-xl border bg-card p-6 sm:grid-cols-2">
        <div>
          <dt className="text-sm text-muted-foreground">Name</dt>
          <dd className="font-medium">{user.name ?? "—"}</dd>
        </div>
        <div>
          <dt className="text-sm text-muted-foreground">E-mail</dt>
          <dd className="break-all font-medium">{user.email}</dd>
        </div>
        <div>
          <dt className="text-sm text-muted-foreground">Role</dt>
          <dd className="font-medium">{user.role === "admin" ? "Administrator" : "Student"}</dd>
        </div>
      </dl>
      <form action={logout}>
        <Button type="submit" variant="outline">
          Sign out
        </Button>
      </form>
    </div>
  );
}
