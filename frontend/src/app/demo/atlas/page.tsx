// Atlas standalone demo: the simulation replay, three recommendations, and the event card.
import type { Metadata } from "next";
import { Archivo } from "next/font/google";
import AtlasExperience from "@/components/atlas/AtlasExperience";
import type { CompactRun } from "@/components/atlas/types";
import recorded from "./recorded-run.json";
import "./atlas.css";

const archivo = Archivo({ subsets: ["latin"], axes: ["wdth"], variable: "--font-archivo" });

export const metadata: Metadata = {
  title: "Atlas by Jump: thousands of trips simulated, three worth taking",
  description: "Atlas evaluates thousands of trip configurations against everyone's budget, schedule and preferences.",
};

export default function AtlasPage() {
  return (
    <main className={`atlas-root ${archivo.variable} min-h-dvh bg-[#0D1117] text-[#EEF2F5] px-5 py-10 sm:px-10`}>
      <div className="mx-auto max-w-6xl">
        <AtlasExperience recorded={recorded as unknown as CompactRun} />
      </div>
    </main>
  );
}
