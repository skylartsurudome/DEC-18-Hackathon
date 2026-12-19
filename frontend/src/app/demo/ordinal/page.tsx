// Standalone Ordinal demo (owned by the Ordinal session). Data comes from the running agent through
// /api/agents/ordinal; a recorded run of the same engine is shown (and labeled) when the backend is offline.
import type { Metadata } from "next";
import OrdinalDemo from "@/components/ordinal/OrdinalDemo";

export const metadata: Metadata = {
  title: "Ordinal by Jump: genuine availability",
  description: "An empty calendar is not free time. Ordinal finds when your group is genuinely free.",
};

export default function OrdinalPage() {
  return <OrdinalDemo />;
}
