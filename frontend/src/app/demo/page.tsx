// Index of the engine demos. Everything here runs on a fictional sample group; each page labels it.
import Link from "next/link";

const demos = [
  { href: "/demo/synapse", name: "Synapse", line: "What does the group actually want?" },
  { href: "/demo/ordinal", name: "Ordinal", line: "When is everyone genuinely free?" },
  { href: "/demo/atlas", name: "Atlas", line: "Thousands of trips simulated, three worth taking." },
  { href: "/demo/nostalgia", name: "Nostalgia", line: "The trip, remembered." },
];

export default function DemoIndex() {
  return (
    <main className="min-h-dvh bg-neutral-950 text-white px-6 py-16">
      <div className="mx-auto max-w-2xl space-y-8">
        <header className="space-y-3">
          <Link href="/" className="text-sm font-bold text-[#FF5A36]">Jump</Link>
          <h1 className="text-4xl sm:text-6xl font-black leading-[0.95]">How Jump plans a trip</h1>
          <p className="text-neutral-400 max-w-[60ch]">
            Four engines, one sample group: six fictional friends planning a Tahoe weekend.{" "}
            <span className="rounded-full bg-amber-400/15 px-2 py-0.5 text-xs font-semibold text-amber-300">Sample data</span>
          </p>
        </header>
        <ul className="grid gap-3 sm:grid-cols-2">
          {demos.map((d) => (
            <li key={d.href}>
              <Link href={d.href} className="block rounded-3xl bg-neutral-900 p-6 hover:bg-neutral-800 transition focus-visible:outline-2 focus-visible:outline-white">
                <p className="text-xl font-bold">{d.name}</p>
                <p className="text-neutral-400">{d.line}</p>
              </Link>
            </li>
          ))}
        </ul>
      </div>
    </main>
  );
}
