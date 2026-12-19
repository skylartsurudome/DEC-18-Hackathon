// Jump home. Plan 2 replaces this with the product landing page; for now it points at the engine demos.
import Link from "next/link";

const agents = [
  { href: "/demo/synapse", name: "Synapse", line: "What does the group actually want?" },
  { href: "/demo/ordinal", name: "Ordinal", line: "When is everyone genuinely free?" },
  { href: "/demo/atlas", name: "Atlas", line: "Hundreds of plans, three great ones." },
  { href: "/demo/nostalgia", name: "Nostalgia", line: "The trip, remembered." },
];

export default function Home() {
  return (
    <main className="min-h-dvh bg-neutral-950 text-white px-6 py-16">
      <div className="mx-auto max-w-2xl space-y-10">
        <header className="space-y-4">
          <p className="text-sm uppercase tracking-[0.3em] text-orange-400">Jump</p>
          <h1 className="text-5xl sm:text-7xl font-black leading-[0.9]">Make it out of the group chat.</h1>
        </header>
        <ul className="grid gap-3 sm:grid-cols-2">
          {agents.map((a) => (
            <li key={a.href}>
              <Link href={a.href} className="block rounded-3xl bg-neutral-900 p-6 hover:bg-neutral-800 transition">
                <p className="text-xl font-bold">{a.name}</p>
                <p className="text-neutral-400">{a.line}</p>
              </Link>
            </li>
          ))}
        </ul>
      </div>
    </main>
  );
}
