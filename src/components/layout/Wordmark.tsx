import Link from "next/link";
import { profile } from "@/data/profile";
import { cn } from "@/lib/utils";

export function Wordmark({ className, onClick }: { className?: string; onClick?: () => void }) {
  const [main, suffix] = profile.wordmark.split(".");
  return (
    <Link
      href="/#home"
      onClick={onClick}
      className={cn("font-display text-[1.0625rem] font-semibold tracking-[0.06em] text-foreground", className)}
      aria-label={`${profile.wordmark} — ${profile.name}, home`}
    >
      {main}
      {suffix && (
        <>
          <span className="text-accent">.</span>
          <span className="text-accent-secondary">{suffix}</span>
        </>
      )}
    </Link>
  );
}
