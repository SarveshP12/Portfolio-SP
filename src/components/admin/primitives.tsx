import type { ReactNode } from "react";
import { Badge } from "@/components/ui/Badge";
import { cn } from "@/lib/utils";

const statusDot: Record<string, string> = {
  succeeded: "bg-status-active",
  connected: "bg-status-active",
  active: "bg-status-active",
  queued: "bg-status-pending animate-pulse",
  running: "bg-status-pending animate-pulse",
  never: "bg-status-idle",
  failed: "bg-danger",
  error: "bg-danger",
  inaccessible: "bg-danger",
  disconnected: "bg-status-idle",
};

export function StatusBadge({ status, label }: { status: string; label?: string }) {
  return (
    <Badge dotClassName={statusDot[status] ?? "bg-status-idle"}>
      <span className="sr-only">Status: </span>
      {label ?? status}
    </Badge>
  );
}

export function ErrorNote({ title = "Error", children, className }: { title?: string; children: ReactNode; className?: string }) {
  return (
    <div role="alert" className={cn("rounded-xl border border-danger/40 bg-danger/5 px-4 py-3 text-sm", className)}>
      <p className="font-mono text-eyebrow uppercase text-danger">{title}</p>
      <div className="mt-1.5 break-words leading-relaxed text-foreground-secondary">{children}</div>
    </div>
  );
}

export function Panel({
  title,
  eyebrow,
  actions,
  children,
  className,
}: {
  title: string;
  eyebrow?: string;
  actions?: ReactNode;
  children: ReactNode;
  className?: string;
}) {
  return (
    <section aria-label={title} className={cn("rounded-2xl border border-border bg-surface/70 p-5 sm:p-6", className)}>
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          {eyebrow && <p className="font-mono text-eyebrow uppercase text-foreground-secondary">{eyebrow}</p>}
          <h2 className="mt-1 font-display text-title text-foreground">{title}</h2>
        </div>
        {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
      </div>
      <div className="mt-5">{children}</div>
    </section>
  );
}

export function Stat({ label, value }: { label: string; value: ReactNode }) {
  return (
    <div className="rounded-xl border border-border bg-background/40 px-4 py-3">
      <dt className="font-mono text-[0.6875rem] uppercase tracking-[0.12em] text-foreground-secondary">{label}</dt>
      <dd className="mt-1 truncate text-sm text-foreground">{value}</dd>
    </div>
  );
}

export function Spinner({ label = "Loading" }: { label?: string }) {
  return (
    <span role="status" className="inline-flex items-center gap-2 text-sm text-foreground-secondary">
      <span aria-hidden className="size-3 animate-spin rounded-full border-2 border-accent-secondary border-t-transparent" />
      {label}
    </span>
  );
}

/** Shared form-control styling for the admin console. */
export const fieldClass =
  "h-10 w-full rounded-xl border border-border bg-background/60 px-3 text-sm text-foreground placeholder:text-foreground-secondary/70 focus:border-accent focus:outline-none";
export const textareaClass =
  "min-h-[4.5rem] w-full rounded-xl border border-border bg-background/60 px-3 py-2 text-sm text-foreground placeholder:text-foreground-secondary/70 focus:border-accent focus:outline-none";

/** Polls a background job until it leaves queued/running (or the timeout passes). */
export async function waitForJob(
  fetchJob: (id: number) => Promise<{ job: { status: string; error: string | null } }>,
  id: number,
  timeoutMs = 180_000,
): Promise<{ status: string; error: string | null }> {
  const started = Date.now();
  for (;;) {
    const { job } = await fetchJob(id);
    if (job.status !== "queued" && job.status !== "running") return job;
    if (Date.now() - started > timeoutMs) return { status: job.status, error: "Still running — check again shortly." };
    await new Promise((r) => setTimeout(r, 1500));
  }
}
