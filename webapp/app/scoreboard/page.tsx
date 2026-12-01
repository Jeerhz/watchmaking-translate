import { redirect } from "next/navigation";

// The scoreboard now lives under each domain; old links open the watchmaking one.
export default function ScoreboardPage() {
  redirect("/watch/scoreboard");
}
