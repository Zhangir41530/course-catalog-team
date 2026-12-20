"use client";

import { startTransition } from "react";
import { useRouter } from "next/navigation";
import { Button } from "@/components/ui/button";

// Shown when a page could not get its data (for example, the API is stopped).
export default function ErrorPage({ reset }: { error: Error & { digest?: string }; reset: () => void }) {
  const router = useRouter();
  return (
    <div role="alert" className="mx-auto flex max-w-lg flex-col items-start gap-4 rounded-xl border bg-card p-8">
      <h1 className="text-2xl font-bold">Something went wrong</h1>
      <p className="text-muted-foreground">
        We could not load this page: the service is not answering right now. Your data is safe. Try again in a
        moment.
      </p>
      <Button
        onClick={() =>
          startTransition(() => {
            router.refresh();
            reset();
          })
        }
      >
        Retry
      </Button>
    </div>
  );
}
