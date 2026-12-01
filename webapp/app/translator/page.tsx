import { redirect } from "next/navigation";

// The Translator now lives under each domain; old links open the watchmaking one.
export default function TranslatorPage() {
  redirect("/watch/translator");
}
