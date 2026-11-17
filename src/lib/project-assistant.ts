/**
 * Project assistant client.
 *
 * Questions go to the backend (POST /public/projects/{slug}/ask, through the
 * same-origin /api/backend proxy). The backend answers only from the
 * project's approved, published documentation and approved progress, and
 * every sentence cites the passages it rests on (file, lines, commit).
 *
 * When the project has no approved documentation, or the backend is
 * unreachable, the reply says so and points to the most related section of
 * this page (simple keyword match) — it never invents an answer.
 */

export interface AssistantSection {
  id: string;
  label: string;
  keywords: string[];
}

export interface AssistantCitation {
  id: string;
  source: "documentation" | "progress";
  section: string;
  text: string;
  classification: string | null;
  repository: string | null;
  path: string | null;
  start_line: number | null;
  end_line: number | null;
  commit_sha: string | null;
  url: string | null;
}

export interface AssistantReply {
  /** llm = Claude answer from cited passages; extractive = best passages verbatim; none = not answerable. */
  mode: "llm" | "extractive" | "none" | "unavailable" | "error";
  sentences: { text: string; citations: string[] }[];
  citations: AssistantCitation[];
  message: string | null;
  related: { id: string; label: string } | null;
}

const SLUG = /^[a-z0-9][a-z0-9-]{0,99}$/;

function safeUrl(value: unknown): string | null {
  if (typeof value !== "string") return null;
  try {
    const url = new URL(value);
    return url.protocol === "https:" && url.hostname === "github.com" ? url.toString() : null;
  } catch {
    return null;
  }
}

function relatedSection(question: string, sections: AssistantSection[]): AssistantReply["related"] {
  const q = question.toLowerCase();
  const best = sections
    .map((s) => ({ s, score: s.keywords.reduce((n, k) => n + (q.includes(k) ? 1 : 0), 0) }))
    .sort((a, b) => b.score - a.score)[0];
  return best && best.score > 0 ? { id: best.s.id, label: best.s.label } : null;
}

export async function askProjectAssistant(
  slug: string,
  question: string,
  sections: AssistantSection[],
): Promise<AssistantReply> {
  const related = relatedSection(question, sections);
  const empty = { sentences: [], citations: [], related };
  if (!SLUG.test(slug)) return { ...empty, mode: "error", message: "This project can't be queried." };
  let res: Response;
  try {
    res = await fetch(`/api/backend/public/projects/${slug}/ask`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ question }),
      signal: AbortSignal.timeout(90_000),
    });
  } catch {
    return { ...empty, mode: "error", message: "The assistant couldn't be reached. Please try again." };
  }
  if (res.status === 429) return { ...empty, mode: "error", message: "Too many questions — please wait a minute." };
  if (res.status === 422) return { ...empty, mode: "error", message: "Please ask a question of 3–500 characters." };
  if (!res.ok) return { ...empty, mode: "error", message: "The assistant is unavailable right now." };

  const data = (await res.json()) as {
    available?: boolean;
    mode?: AssistantReply["mode"];
    answer?: { text: string; citations: string[] }[];
    citations?: AssistantCitation[];
    message?: string;
  };
  if (!data.available) {
    return { ...empty, mode: "unavailable", message: data.message ?? "No approved documentation is available yet." };
  }
  const citations = (data.citations ?? []).map((c) => ({ ...c, url: safeUrl(c.url) }));
  const known = new Set(citations.map((c) => c.id));
  // Only sentences whose every citation is present are shown.
  const sentences = (data.answer ?? []).filter((s) => s.citations.length > 0 && s.citations.every((id) => known.has(id)));
  return {
    mode: sentences.length ? (data.mode ?? "extractive") : "none",
    sentences,
    citations,
    message: sentences.length ? null : (data.message ?? "The approved documentation doesn't cover that question."),
    related: sentences.length ? null : related,
  };
}
