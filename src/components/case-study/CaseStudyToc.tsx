"use client";

import { motion } from "motion/react";
import { useEffect, useState } from "react";
import { cn } from "@/lib/utils";

/**
 * Table of contents with scroll-spy. Desktop: sticky vertical list.
 * Mobile: a horizontally scrolling strip pinned under the nav.
 */
export function CaseStudyToc({ items }: { items: { id: string; label: string }[] }) {
  const [active, setActive] = useState(items[0]?.id ?? null);

  useEffect(() => {
    const els = items.map((i) => document.getElementById(i.id)).filter((e): e is HTMLElement => !!e);
    const observer = new IntersectionObserver(
      (entries) => {
        for (const e of entries) if (e.isIntersecting) setActive(e.target.id);
      },
      { rootMargin: "-30% 0px -60% 0px" },
    );
    els.forEach((el) => observer.observe(el));
    return () => observer.disconnect();
  }, [items]);

  return (
    <>
      {/* Mobile strip */}
      <nav aria-label="On this page" className="sticky top-[var(--nav-height)] z-20 -mx-4 border-b border-border bg-background/90 backdrop-blur-md lg:hidden">
        <ul className="flex gap-1 overflow-x-auto px-4 py-2 [scrollbar-width:none]">
          {items.map((i) => (
            <li key={i.id} className="shrink-0">
              <a
                href={`#${i.id}`}
                aria-current={active === i.id ? "location" : undefined}
                className={cn("block rounded-full px-3 py-1 text-xs", active === i.id ? "bg-accent/15 text-foreground" : "text-foreground-secondary")}
              >
                {i.label}
              </a>
            </li>
          ))}
        </ul>
      </nav>

      {/* Desktop list */}
      <nav aria-label="On this page" className="hidden lg:block">
        <p className="font-mono text-eyebrow uppercase text-foreground-secondary">On this page</p>
        <ul className="relative mt-4 space-y-0.5 border-l border-border">
          {items.map((i, n) => {
            const isActive = active === i.id;
            return (
              <li key={i.id} className="relative">
                {isActive && (
                  <motion.span layoutId="toc-active" aria-hidden className="absolute -left-px top-0 h-full w-[2px] bg-accent" transition={{ type: "spring", stiffness: 400, damping: 34 }} />
                )}
                <a
                  href={`#${i.id}`}
                  aria-current={isActive ? "location" : undefined}
                  className={cn("flex gap-2.5 py-1.5 pl-4 text-[0.8125rem] transition-colors", isActive ? "text-foreground" : "text-foreground-secondary hover:text-foreground")}
                >
                  <span aria-hidden className="font-mono text-[0.625rem] leading-5 text-foreground-secondary/60">
                    {String(n + 1).padStart(2, "0")}
                  </span>
                  {i.label}
                </a>
              </li>
            );
          })}
        </ul>
      </nav>
    </>
  );
}
