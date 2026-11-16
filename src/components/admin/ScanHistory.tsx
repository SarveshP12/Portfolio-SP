import { formatBytes, formatDate } from "@/lib/admin/api";
import type { Scan } from "@/types/admin";
import { StatusBadge } from "./primitives";

export function ScanHistory({ scans }: { scans: Scan[] }) {
  if (scans.length === 0) return <p className="text-sm text-foreground-secondary">No scans yet.</p>;
  return (
    <ol className="space-y-3">
      {scans.map((s) => (
        <li key={s.id} className="rounded-xl border border-border bg-background/40 p-4">
          <div className="flex flex-wrap items-center gap-3 text-sm">
            <StatusBadge status={s.status} />
            <span className="font-mono text-[0.6875rem] uppercase tracking-[0.12em] text-foreground-secondary">{s.trigger}</span>
            <span className="text-foreground-secondary">{formatDate(s.started_at ?? s.created_at)}</span>
            {s.commit_sha && <code className="font-mono text-xs text-foreground-secondary">{s.branch} @ {s.commit_sha.slice(0, 7)}</code>}
          </div>
          {s.status === "succeeded" && (
            <p className="mt-2 text-xs text-foreground-secondary">
              {s.files_recorded.toLocaleString()} files recorded · {s.files_inspected} parsed · {s.files_excluded} excluded ·{" "}
              {formatBytes(s.bytes_fetched)} fetched
              {s.tree_truncated && " · tree truncated by GitHub"}
            </p>
          )}
          {s.limits_hit.length > 0 && (
            <p className="mt-1 text-xs text-status-pending">Scan limits reached: {s.limits_hit.join(", ")}</p>
          )}
          {s.error && <p className="mt-2 text-xs text-danger">{s.error}</p>}
          {s.warnings.length > 0 && (
            <details className="mt-2 text-xs text-foreground-secondary">
              <summary className="cursor-pointer">{s.warnings.length} warning{s.warnings.length === 1 ? "" : "s"}</summary>
              <ul className="mt-1 list-disc space-y-0.5 pl-5">
                {s.warnings.map((w, i) => (
                  <li key={i} className="break-words">{w}</li>
                ))}
              </ul>
            </details>
          )}
        </li>
      ))}
    </ol>
  );
}
