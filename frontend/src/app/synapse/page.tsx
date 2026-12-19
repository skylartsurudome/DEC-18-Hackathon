// Owned by the Synapse session. Standalone Synapse demo: chat replay, per-friend signals, live consensus.
import type { Metadata } from "next";
import { SynapseScene } from "@/components/synapse/SynapseScene";

export const metadata: Metadata = {
  title: "Synapse · Jump",
  description: "Turn a messy group chat into one plan that balances everyone.",
};

export default function SynapsePage() {
  return <SynapseScene />;
}
