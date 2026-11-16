"use client";

import { ArrowDown, Bot, Loader2, Send, Sparkles } from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import { useEffect, useRef, useState } from "react";
import { askProjectAssistant, type AssistantReply, type AssistantSection } from "@/lib/project-assistant";
import { cn } from "@/lib/utils";

type Message = { id: number; role: "user"; text: string } | { id: number; role: "assistant"; reply: AssistantReply };

/**
 * Visual foundation for a project-specific assistant. Uses the documented
 * mock handler — every reply is labelled "Mock" and never answers the question.
 */
export function ProjectAssistant({
  projectTitle,
  suggestions,
  sections,
}: {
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
    const reply = await askProjectAssistant(question, projectTitle, sections);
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
        <span className="inline-flex items-center gap-1.5 rounded-full border border-dashed border-status-pending/50 px-2 py-0.5 font-mono text-[0.5625rem] uppercase tracking-[0.12em] text-status-pending">
          <span aria-hidden className="size-1.5 rounded-full bg-status-pending" />
          Preview · mock replies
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
              The assistant isn’t connected to a model yet — replies are placeholders that point you to the right section.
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
                  <div className="max-w-[85%] rounded-2xl rounded-bl-md border border-border bg-background/60 px-3.5 py-2.5">
                    <p className="mb-1 font-mono text-[0.5625rem] uppercase tracking-[0.12em] text-status-pending">Mock response</p>
                    <p className="text-sm leading-relaxed text-foreground/85">{m.reply.text}</p>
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
