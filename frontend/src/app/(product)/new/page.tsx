import type { Metadata } from "next";
import NewPlanForm from "@/components/plan/NewPlanForm";

export const metadata: Metadata = { title: "Start a plan | Jump" };

export default function NewPlan() {
  return (
    <main className="mx-auto max-w-xl px-5 pb-10 pt-10 sm:px-0">
      <h1 className="font-display text-[clamp(2.6rem,8vw,4.4rem)] font-[900] leading-[0.9] tracking-[-0.03em] [font-stretch:125%]">
        Start a plan
      </h1>
      <p className="mb-10 mt-4 max-w-[46ch] text-lg text-paper/80">
        Takes a minute. Then you&apos;ll get a link to drop in the group chat.
      </p>
      <NewPlanForm />
    </main>
  );
}
