import type { Metadata } from "next";
import Link from "next/link";
import { Prose } from "@/components/plan/Prose";

export const metadata: Metadata = { title: "Terms | Jump" };

export default function Terms() {
  return (
    <Prose title="Terms" updated="December 21, 2026">
      <p>These terms cover using Jump to plan trips with your friends. By using Jump, you agree to them.</p>

      <section>
        <h2>What Jump does</h2>
        <p>
          Jump suggests trip options from what you and your friends enter: your answers, and the places, prices,
          activities and cars the organizer adds. The options are suggestions, not promises.
        </p>
      </section>

      <section>
        <h2>Jump doesn&apos;t book or pay for anything</h2>
        <p>
          Prices in Jump come from the people in your plan and are estimates. Check the real price and the details before
          you book anything. Any booking or payment is between you and whoever you book with.
        </p>
      </section>

      <section>
        <h2>Use your own judgment</h2>
        <p>
          Check the weather, road conditions, opening hours and local rules before you go. Drive safely: Jump&apos;s travel
          times are estimates. You use Jump at your own risk.
        </p>
      </section>

      <section>
        <h2>Your content</h2>
        <ul>
          <li>You own what you add: your answers, photos and messages.</li>
          <li>You let Jump store what you add and show it to the people in your plan, and use it to make your
            group&apos;s options and recap. That&apos;s all Jump uses it for.</li>
          <li>You can delete it as described on the <Link href="/privacy" className="text-lake underline underline-offset-4">privacy page</Link>.</li>
        </ul>
      </section>

      <section>
        <h2>Be decent</h2>
        <ul>
          <li>Only add photos you have the right to share, of people who are fine being in them.</li>
          <li>Don&apos;t add anything illegal, hateful or harassing, or use Jump to spam people.</li>
          <li>Don&apos;t try to get into plans you weren&apos;t invited to or to overload the service.</li>
        </ul>
        <p>Jump may remove content or plans that break these rules.</p>
      </section>

      <section>
        <h2>Age</h2>
        <p>You need to be at least 13 to use Jump.</p>
      </section>

      <section>
        <h2>The fine print</h2>
        <p>
          Jump is provided as it is, without warranties. As far as the law allows, Jump isn&apos;t liable for trips,
          bookings, costs or anything else that comes from using it. Jump may change or stop the service, and may update
          these terms; the date at the top says when they last changed.
        </p>
      </section>
    </Prose>
  );
}
