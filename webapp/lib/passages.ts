// Recognise a magazine passage that was pasted rather than picked from the list.
//
// Raters copy passages from documents that carry labels ("French source:"), other quote
// marks, other apostrophes or other line breaks; the published translation should join the
// comparison all the same, and the label should not be translated.

export interface Passage {
  id: string;
  title: string;
  fr: string;
  en: string;
  de: string;
}

type Src = "fr" | "en";

/** Lines that only label what follows: "French source:", "Texte source :", "German reference (GMT):" */
const LABEL = /^\s*(?:(?:french|english|german|français|anglais|allemand|französisch|englisch|deutsch|source|original|ausgangs|texte?|text|quelle)[\w\s()'’,.-]{0,60}?)\s*:\s*/i;

function plain(text: string): string {
  return text
    .normalize("NFC")
    .toLowerCase()
    .replace(/[’‘ʼ`´]/g, "'")
    .replace(/[«»“”„‟‹›"]/g, '"')
    .replace(/[‐-―−]/g, "-")
    .replace(/\u00ad/g, "") // soft hyphens from PDFs
    .replace(/[\s\u00a0\u202f]+/g, " ")
    .replace(/ ([:;!?»])/g, "$1") // French spacing before punctuation
    .trim();
}

/** The pasted text without leading labels. Only used to compare with the passages: a sentence
 *  that happens to start like a label ("Source de fierté : …") just fails to match. */
export function stripLabels(text: string): string {
  return text
    .split("\n")
    .map((line) => line.replace(LABEL, ""))
    .join("\n")
    .trim();
}

/**
 * The passage this text is, or null. Equal once labels, quotes, apostrophes and spacing are
 * set aside; or the passage whole inside the text with at most 15 % more around it (a stray
 * heading, a page number). Never a passage that is only part of the text.
 */
export function findPassage<T extends Passage>(text: string, passages: T[], src: Src): T | null {
  const body = plain(stripLabels(text));
  if (body.length < 40) return null;
  for (const p of passages) {
    const own = p[src]?.trim() ? plain(p[src]) : "";
    if (!own) continue;
    if (own === body) return p;
    if (body.includes(own) && body.length <= own.length * 1.15) return p;
  }
  return null;
}
