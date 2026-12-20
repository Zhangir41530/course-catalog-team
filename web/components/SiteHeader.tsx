import Link from "next/link";
import { GraduationCap } from "lucide-react";
import { getOptionalUser } from "@/lib/dal";
import { NavLinks } from "@/components/NavLinks";

// Server Component: knows who is signed in; only the active-link highlight runs in the browser.
export async function SiteHeader() {
  const user = await getOptionalUser();
  const links = [
    { href: "/courses", label: "Catalog" },
    { href: "/about", label: "About" },
    ...(user?.role === "student"
      ? [
          { href: "/my-courses", label: "My courses" },
          { href: "/favorites", label: "Favorites" },
        ]
      : []),
    ...(user ? [{ href: "/assistant", label: "Assistant" }] : []),
    ...(user?.role === "admin" ? [{ href: "/admin/courses", label: "Admin" }] : []),
  ];

  return (
    <header className="sticky top-0 z-20 border-b bg-background/85 backdrop-blur">
      <div className="mx-auto flex max-w-6xl flex-wrap items-center gap-x-6 gap-y-2 px-4 py-3 sm:px-6">
        <Link href="/" className="flex items-center gap-2 rounded-full pr-2 text-lg font-bold text-primary">
          <span className="grid size-8 place-items-center rounded-full bg-primary text-primary-foreground">
            <GraduationCap aria-hidden className="size-5" />
          </span>
          <span style={{ fontFamily: "var(--font-display)" }}>Studium</span>
        </Link>
        <NavLinks links={links} />
        <div className="ml-auto flex items-center gap-2 text-sm">
          {user ? (
            <Link
              href="/account"
              className="flex items-center gap-2 rounded-full border bg-card px-3 py-1.5 font-medium hover:bg-muted"
            >
              <span
                aria-hidden
                className="grid size-6 place-items-center rounded-full bg-accent text-xs font-bold text-accent-foreground"
              >
                {(user.name ?? user.email).slice(0, 1).toUpperCase()}
              </span>
              <span className="max-w-[10rem] truncate">{user.name ?? user.email}</span>
            </Link>
          ) : (
            <>
              <Link href="/login" className="rounded-full px-3 py-1.5 font-medium hover:bg-muted">
                Sign in
              </Link>
              <Link
                href="/register"
                className="rounded-full bg-primary px-4 py-1.5 font-semibold text-primary-foreground hover:brightness-110"
              >
                Join
              </Link>
            </>
          )}
        </div>
      </div>
    </header>
  );
}
