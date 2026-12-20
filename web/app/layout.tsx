import type { Metadata } from "next";
import { headers } from "next/headers";
import { SiteHeader } from "@/components/SiteHeader";
import "./globals.css";

export const metadata: Metadata = {
  title: { default: "Studium", template: "%s · Studium" },
  description: "Studium: video courses for web developers. Browse the catalog, enroll and track your progress.",
};

export default async function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  // reading the headers makes every page dynamic, so each response gets its own CSP nonce
  await headers();
  return (
    <html lang="en">
      <body className="flex min-h-screen flex-col">
        <a
          href="#content"
          className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-3 focus:z-50 focus:rounded-full focus:bg-card focus:px-4 focus:py-2"
        >
          Skip to content
        </a>
        <SiteHeader />
        <main id="content" className="mx-auto w-full max-w-6xl flex-1 px-4 py-8 sm:px-6 sm:py-12">
          {children}
        </main>
        <footer className="border-t">
          <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-2 px-4 py-6 text-sm text-muted-foreground sm:px-6">
            <span>Studium · a course catalog team project</span>
            <span>Next.js · FastAPI · PostgreSQL</span>
          </div>
        </footer>
      </body>
    </html>
  );
}
