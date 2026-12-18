// Embeddable (iframe-able) Nostalgia story player: /nostalgia/embed?sample=tahoe&viewer=usr_leo
import { RecapStudio } from "@/components/nostalgia/RecapStudio";
import "@/components/nostalgia/nostalgia.css";

export default function NostalgiaEmbed() {
  return <RecapStudio embed />;
}
