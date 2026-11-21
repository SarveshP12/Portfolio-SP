"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { cn } from "@/lib/utils";

const LINKS = [
  { href: "/admin", label: "Repositories" },
  { href: "/admin/activity", label: "Activity" },
  { href: "/admin/progress", label: "Progress" },
  { href: "/admin/writing", label: "Writing" },
];

export function AdminNav() {
  const pathname = usePathname();
  return (
    <nav aria-label="Admin sections" className="mb-8 flex flex-wrap gap-1 rounded-xl border border-border bg-surface/50 p-1">
      {LINKS.map((l) => {
        const active = pathname === l.href;
        return (
          <Link
            key={l.href}
            href={l.href}
            aria-current={active ? "page" : undefined}
            className={cn(
              "rounded-lg px-3.5 py-1.5 text-sm transition-colors",
              active ? "bg-accent/15 text-foreground" : "text-foreground-secondary hover:text-foreground",
            )}
          >
            {l.label}
          </Link>
        );
      })}
    </nav>
  );
}
