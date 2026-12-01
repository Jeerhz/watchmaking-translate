import { redirect } from "next/navigation";

// The comparison now lives under each domain; old links open the watchmaking one.
export default function ComparePage() {
  redirect("/watch");
}
