// Every sentence here describes what the code does today (backend/jump_api, frontend/src/lib/plan-client.ts).
// Change the code and this page together.
import type { Metadata } from "next";
import { Prose } from "@/components/plan/Prose";

export const metadata: Metadata = { title: "Privacy | Jump" };

export default function Privacy() {
  return (
    <Prose title="Privacy" updated="December 21, 2026">
      <p>
        Jump helps friends plan a trip together. This page says what Jump keeps, who can see it, and how to delete it.
      </p>

      <section>
        <h2>What Jump keeps</h2>
        <ul>
          <li>The plan: its name and idea, the date range and trip length, where you&apos;re leaving from, and the places,
            activities, rentals and gas price the organizer adds.</li>
          <li>For each person: the name they join with, what they&apos;re into, the most they&apos;d spend, the days they
            can&apos;t do, and how many seats their car has.</li>
          <li>The options Jump works out, the option the group picks, and each person&apos;s answer to it (in, maybe or
            can&apos;t make it).</li>
          <li>Photos and favorite messages people add after the trip, and the recap story made from them.</li>
          <li>For each person&apos;s device, a private key that lets it change that person&apos;s answers. Jump stores
            only a fingerprint (hash) of the key; the key itself stays in your browser&apos;s storage.</li>
          <li>To stop abuse, recent requests are counted by IP address. These counts are deleted once they&apos;re a
            day old, the next time anyone saves something on Jump.</li>
        </ul>
        <p>Jump keeps a plan until its organizer deletes it.</p>
      </section>

      <section>
        <h2>Who can see what</h2>
        <ul>
          <li><strong>Anyone with the plan&apos;s link</strong> can see its name, idea and dates, and the names of the
            people in it and whether they&apos;ve answered. Share the link only with the group.</li>
          <li><strong>People in the plan</strong> see the places, the options and the chosen trip, who&apos;s in, and each
            person&apos;s share of the costs.</li>
          <li><strong>Only you</strong> see your own answers: what you&apos;re into, your budget and the days you can&apos;t
            do. Everyone else only sees whether an option works for you: that it fits everyone&apos;s
            budget, and, if you can&apos;t make an option&apos;s dates, only that you can&apos;t make them. In a plan
            with just two people, which options fit can hint at the other person&apos;s budget, since only two budgets
            decide it.</li>
          <li><strong>Photos and messages</strong> are visible only to people in the plan. Photos are shown through
            links that stop working after an hour.</li>
        </ul>
      </section>

      <section>
        <h2>Your group chat</h2>
        <p>
          If you paste your group chat when you start a plan, Jump reads it once to suggest what each person is into, and
          then discards it. The chat itself is never stored; only the suggested interests are kept, to pre-fill each
          person&apos;s answers, and a person&apos;s suggestion is deleted once they answer or leave.
        </p>
      </section>

      <section>
        <h2>Photos</h2>
        <p>
          When you upload a photo, Jump removes its location (GPS) data before storing it and keeps the date it was taken,
          for the recap. Very large photos are made smaller in your browser first, which removes all of their extra data,
          the date included. Photos are never sent to an AI service.
        </p>
      </section>

      <section>
        <h2>AI</h2>
        <p>
          When Jump&apos;s AI features are turned on, the plan&apos;s one-line idea and the group chat you paste (up to
          its latest 300 messages) are sent to Anthropic, the company that provides the AI, to work out what people are
          into. Budgets, dates, schedules and photos are never sent.
        </p>
      </section>

      <section>
        <h2>Deleting things</h2>
        <ul>
          <li>Anyone can remove their own photos and messages, and a favorite message that quotes them. Removing one
            also deletes the plan&apos;s recap, which may show it; the organizer can make a new one from what&apos;s
            left.</li>
          <li>Anyone can leave a plan. Leaving deletes your answers, your reply to the trip, and your photos and
            messages in it, and the recap too, since it may show you.</li>
          <li>The organizer can remove a person from the plan, which deletes the same things for that person.</li>
          <li>The organizer can delete the whole plan, which deletes everything in it for everyone, including every
            photo.</li>
        </ul>
      </section>

      <section>
        <h2>What Jump doesn&apos;t do</h2>
        <ul>
          <li>Jump doesn&apos;t sell your data, show ads, or use your information for anything except your plans.</li>
          <li>Jump doesn&apos;t use cookies or analytics trackers. Your browser&apos;s storage keeps the private key for
            each plan you&apos;re in.</li>
          <li>Jump doesn&apos;t book or pay for anything.</li>
        </ul>
        <p>
          The companies that host Jump&apos;s website, database and photo storage process this information for Jump, to
          run the service.
        </p>
      </section>
    </Prose>
  );
}
