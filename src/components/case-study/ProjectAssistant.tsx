"use client";

import { ArrowDown, Bot, ExternalLink, Loader2, Send, Sparkles } from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import { useEffect, useRef, useState } from "react";
import { askProjectAssistant, type AssistantReply, type AssistantSection } from "@/lib/project-assistant";
import { cn } from "@/lib/utils";

type Message = { id: number; role: "user"; text: string } | { id: number; role: "assistant"; reply: AssistantReply };

const MODE_LABEL: Record<AssistantReply["mode"], string> = {
  llm: "Answer · from approved documentation",
  extractive: "Excerpts · from approved documentation",
  none: "Not covered",
  unavailable: "No approved documentation",
  error: "Unavailable",
};

/**
 * Project-specific assistant. Answers come from the backend, which uses only
 * this project's approved, published documentation; every sentence cites the
 * source passages (file, lines, commit). See src/lib/project-assistant.ts.
 */
export function ProjectAssistant({
  slug,
  projectTitle,
  suggestions,
  sections,
}: {
  slug: string;
  projectTitle: string;
  suggestions: string[];
  sections: AssistantSection[];
}) {
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const listRef = useRef<HTMLDivElement>(null);
  const nextId = useRef(0);

  useEffect(() => {
    listRef.current?.scrollTo({ top: listRef.current.scrollHeight, behavior: "smooth" });
  }, [messages, loading]);

  const ask = async (q: string) => {
    const question = q.trim();
    if (!question || loading) return;
    setMessages((m) => [...m, { id: nextId.current++, role: "user", text: question }]);
    setInput("");
    setLoading(true);
    const reply = await askProjectAssistant(slug, question, sections);
    setMessages((m) => [...m, { id: nextId.current++, role: "assistant", reply }]);
    setLoading(false);
  };

  return (
    <div className="overflow-hidden rounded-2xl border border-border bg-surface/40">
      <div className="flex items-center justify-between gap-3 border-b border-border px-5 py-3">
        <p className="flex items-center gap-2 text-sm font-medium text-foreground">
          <Sparkles aria-hidden className="size-4 text-accent-secondary" />
          Ask me anything about this project
        </p>
        <span className="inline-flex items-center gap-1.5 rounded-full border border-border px-2 py-0.5 font-mono text-[0.5625rem] uppercase tracking-[0.12em] text-foreground-secondary">
          <span aria-hidden className="size-1.5 rounded-full bg-accent-secondary" />
          Cited answers
        </span>
      </div>

      <div ref={listRef} className="h-72 space-y-3 overflow-y-auto px-5 py-4" aria-live="polite" aria-busy={loading}>
        {messages.length === 0 && !loading ? (
          <div className="flex h-full flex-col items-center justify-center text-center">
            <span className="grid size-10 place-items-center rounded-full border border-border text-accent-secondary">
              <Bot aria-hidden className="size-5" />
            </span>
            <p className="mt-3 text-sm text-foreground">No questions yet.</p>
            <p className="mt-1 max-w-xs text-xs text-foreground-secondary">
              Answers come only from this project’s approved documentation, with a citation to the source file for every sentence.
            </p>
          </div>
        ) : (
          <AnimatePresence initial={false}>
            {messages.map((m) => (
              <motion.div
                key={m.id}
                initial={{ opacity: 0, y: 8 }}
                animate={{ opacity: 1, y: 0 }}
                className={cn("flex", m.role === "user" ? "justify-end" : "justify-start")}
              >
                {m.role === "user" ? (
                  <p className="max-w-[80%] rounded-2xl rounded-br-md bg-accent/20 px-3.5 py-2 text-sm text-foreground">{m.text}</p>
                ) : (
                  <div className="max-w-[85%] rounded-2xl rounded-bl-md border border-border bg-background/60 px-3.5 py-2.5" data-testid="assistant-reply" data-mode={m.reply.mode}>
                    <p
                      className={cn(
                        "mb-1 font-mono text-[0.5625rem] uppercase tracking-[0.12em]",
                        m.reply.sentences.length ? "text-accent-secondary" : "text-status-pending",
                      )}
                    >
                      {MODE_LABEL[m.reply.mode]}
                    </p>
                    {m.reply.sentences.length > 0 ? (
                      <p className="text-sm leading-relaxed text-foreground/85">
                        {m.reply.sentences.map((s, i) => (
                          <span key={i}>
                            {s.text}{" "}
                            {s.citations.map((id) => (
                              <sup key={id} className="font-mono text-[0.625rem] text-accent-secondary">
                                [{id}]
                              </sup>
                            ))}{" "}
                          </span>
                        ))}
                      </p>
                    ) : (
                      <p className="text-sm leading-relaxed text-foreground/85">{m.reply.message}</p>
                    )}
                    {m.reply.sentences.length > 0 && m.reply.citations.length > 0 && (
                      <ol className="mt-2.5 space-y-1 border-t border-border pt-2" aria-label="Sources">
                        {m.reply.citations.map((c) => {
                          const loc = c.path ? `${c.path}${c.start_line ? `:${c.start_line}${c.end_line && c.end_line !== c.start_line ? `-${c.end_line}` : ""}` : ""}` : c.section;
                          return (
                            <li key={c.id} className="flex items-start gap-1.5 text-xs text-foreground-secondary">
                              <span className="font-mono text-accent-secondary">[{c.id}]</span>
                              {c.url ? (
                                <a href={c.url} target="_blank" rel="noopener noreferrer" className="inline-flex min-w-0 items-center gap-1 break-all hover:text-foreground hover:underline">
                                  {loc}
                                  {c.commit_sha && <span className="font-mono text-foreground/40">@{c.commit_sha.slice(0, 7)}</span>}
                                  <ExternalLink aria-hidden className="size-3 shrink-0" />
                                </a>
                              ) : (
                                <span className="min-w-0 break-all">{loc}</span>
                              )}
                            </li>
                          );
                        })}
                      </ol>
                    )}
                    {m.reply.related && (
                      <a href={`#${m.reply.related.id}`} className="mt-2 inline-flex items-center gap-1 text-xs font-medium text-accent-secondary hover:underline">
                        Go to {m.reply.related.label} <ArrowDown aria-hidden className="size-3" />
                      </a>
                    )}
                  </div>
                )}
              </motion.div>
            ))}
            {loading && (
              <motion.p key="loading" initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="flex items-center gap-2 text-xs text-foreground-secondary">
                <Loader2 aria-hidden className="size-3.5 animate-spin" /> Thinking…
              </motion.p>
            )}
          </AnimatePresence>
        )}
      </div>

      <div className="border-t border-border px-5 py-4">
        {suggestions.length > 0 && (
          <ul className="mb-3 flex flex-wrap gap-2" aria-label="Suggested questions">
            {suggestions.map((s) => (
              <li key={s}>
                <button
                  type="button"
                  disabled={loading}
                  onClick={() => ask(s)}
                  className="rounded-full border border-border px-3 py-1 text-xs text-foreground/80 transition-colors hover:border-accent/50 hover:text-foreground disabled:opacity-50"
                >
                  {s}
                </button>
              </li>
            ))}
          </ul>
        )}
        <form
          onSubmit={(e) => {
            e.preventDefault();
            ask(input);
          }}
          className="flex gap-2"
        >
          <label className="sr-only" htmlFor="assistant-input">
            Ask a question about {projectTitle}
          </label>
          <input
            id="assistant-input"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Ask about the architecture, stack, decisions…"
            className="h-10 flex-1 rounded-xl border border-border bg-background/50 px-3.5 text-sm text-foreground placeholder:text-foreground/35 focus:border-accent/60 focus:outline-none"
          />
          <button
            type="submit"
            disabled={loading || !input.trim()}
            className="grid size-10 place-items-center rounded-xl bg-gradient-to-r from-accent-tint to-accent-secondary text-accent-foreground disabled:opacity-40"
          >
            {loading ? <Loader2 aria-hidden className="size-4 animate-spin" /> : <Send aria-hidden className="size-4" />}
            <span className="sr-only">Send</span>
          </button>
        </form>
      </div>
    </div>
  );
}
