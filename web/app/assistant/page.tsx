import type { Metadata } from "next";
import { AssistantPanels } from "@/components/AssistantPanels";
import { verifySession } from "@/lib/dal";

export const metadata: Metadata = { title: "Assistant" };

// UI-05: recommendations (AI-02), search by meaning (AI-06) and questions about the catalog (AI-07).
export default async function AssistantPage() {
  await verifySession();
  return (
    <section className="flex flex-col gap-6">
      <header>
        <h1 className="text-3xl font-bold">Assistant</h1>
        <p className="text-muted-foreground">
          Get course ideas, search by meaning or ask a question. Up to 10 requests a minute.
        </p>
      </header>
      <AssistantPanels />
    </section>
  );
}
