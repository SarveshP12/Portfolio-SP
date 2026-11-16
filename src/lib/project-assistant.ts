/**
 * Project assistant — MOCK HANDLER.
 *
 * No language model or repository retrieval is connected. This handler never
 * invents an answer: it says plainly that the assistant isn't connected and
 * points to the section of the page most related to the question (simple
 * keyword match over the sections that exist).
 *
 * FUTURE: replace `askProjectAssistant` with a call to a retrieval-backed
 * endpoint that answers from this project's documentation; keep the same
 * return shape so the UI doesn't change.
 */

export interface AssistantSection {
  id: string;
  label: string;
  keywords: string[];
}

export interface AssistantReply {
  text: string;
  mock: true;
  related: { id: string; label: string } | null;
}

/** Small artificial delay so the loading state is visible; documented, not hidden. */
const MOCK_LATENCY_MS = 450;

export async function askProjectAssistant(question: string, projectTitle: string, sections: AssistantSection[]): Promise<AssistantReply> {
  await new Promise((r) => setTimeout(r, MOCK_LATENCY_MS));
  const q = question.toLowerCase();
  const best = sections
    .map((s) => ({ s, score: s.keywords.reduce((n, k) => n + (q.includes(k) ? 1 : 0), 0) }))
    .sort((a, b) => b.score - a.score)[0];
  const related = best && best.score > 0 ? { id: best.s.id, label: best.s.label } : null;

  return {
    mock: true,
    related,
    text: related
      ? `I'm not connected to a model yet, so I can't answer questions about ${projectTitle} directly. The "${related.label}" section of this page is the closest match.`
      : `I'm not connected to a model yet, so I can't answer questions about ${projectTitle} directly. The table of contents lists everything documented so far.`,
  };
}
