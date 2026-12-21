// The plan page. The shell renders instantly; the plan id resolves inside Suspense (Cache Components).
import type { Metadata } from "next";
import { Suspense } from "react";
import PlanPage from "@/components/plan/PlanPage";

export const metadata: Metadata = {
  title: "A plan on Jump",
  // A plan link is how friends get in: keep it out of search results and out of Referer headers.
  robots: { index: false, follow: false },
  referrer: "no-referrer",
};

export default function Page({ params }: PageProps<"/p/[id]">) {
  return (
    <main>
      <Suspense fallback={<p className="px-5 py-10 text-fog sm:px-10">Loading the plan…</p>}>
        {params.then(({ id }) => <PlanPage id={id} />)}
      </Suspense>
    </main>
  );
}
