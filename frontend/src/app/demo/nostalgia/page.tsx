// Nostalgia standalone demo: story player + edit/approve + share. Components live in src/components/nostalgia/.
import type { Metadata } from "next";

import { RecapStudio } from "@/components/nostalgia/RecapStudio";
import "@/components/nostalgia/nostalgia.css";

export const metadata: Metadata = {
  title: "Nostalgia by Jump: the trip, remembered",
  description: "Turn photos, videos and the group chat into a story recap people actually want to share.",
};

export default function NostalgiaPage() {
  return <RecapStudio />;
}
