// Shell for the product pages (landing, start a plan, the plan page): one typeface, the Jump palette, a small
// header and footer. The engine demos under /demo keep their own shells.
import Link from "next/link";
import { archivo } from "../fonts";

export default function ProductLayout({ children }: LayoutProps<"/">) {
  return (
    <div className={`jump-root ${archivo.variable} font-jump flex min-h-dvh flex-col bg-night text-paper`}>
      <header className="px-5 pt-5 sm:px-10">
        <Link href="/" className="font-display text-2xl font-[900] tracking-[-0.03em] [font-stretch:125%] focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-paper">
          Jump
        </Link>
      </header>
      <div className="flex-1">{children}</div>
      <footer className="px-5 pb-8 pt-16 text-sm text-fog sm:px-10">
        <nav aria-label="Footer" className="flex flex-wrap gap-x-6 gap-y-2">
          <Link href="/demo" className="hover:text-paper focus-visible:outline-2 focus-visible:outline-paper">See a sample plan</Link>
          <Link href="/privacy" className="hover:text-paper focus-visible:outline-2 focus-visible:outline-paper">Privacy</Link>
          <Link href="/terms" className="hover:text-paper focus-visible:outline-2 focus-visible:outline-paper">Terms</Link>
        </nav>
      </footer>
    </div>
  );
}
