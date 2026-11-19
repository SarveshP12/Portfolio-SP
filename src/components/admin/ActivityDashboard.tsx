"use client";

import { ArrowUpRight, RefreshCw } from "lucide-react";
import { useCallback, useEffect, useMemo, useState } from "react";
import { buttonStyles } from "@/components/ui/Button";
import { ContributionHeatmap } from "@/components/sections/activity/ContributionHeatmap";
import { adminApi, formatDate } from "@/lib/admin/api";
import { cn } from "@/lib/utils";
import type { Repository } from "@/types/admin";
import type { ActivitySummary } from "@/types/progress";
import { ErrorNote, fieldClass, Panel, Spinner, Stat, StatusBadge, waitForJob } from "./primitives";
import { WebhookDeliveries } from "./WebhookDeliveries";

const TYPES: { id: string; label: string }[] = [
  { id: "commit", label: "Commits" },
  { id: "pull_request", label: "Pull requests" },
  { id: "pull_request_merged", label: "Merged PRs" },
  { id: "issue", label: "Issues" },
  { id: "release", label: "Releases" },
  { id: "branch_update", label: "Branch updates" },
  { id: "workflow_run", label: "CI runs" },
];
const typeLabel = Object.fromEntries(TYPES.map((t) => [t.id, t.label]));

const PRESETS = [
  { id: "30", label: "30 days" },
  { id: "90", label: "90 days" },
  { id: "365", label: "12 months" },
  { id: "custom", label: "Custom" },
] as const;
type Preset = (typeof PRESETS)[number]["id"];
type Period = "daily" | "weekly" | "monthly";

const isoDay = (d: Date) => d.toISOString().slice(0, 10);
const daysAgo = (n: number) => isoDay(new Date(Date.now() - n * 86_400_000));

function Bars({ rows }: { rows: { label: string; total: number; counts: Record<string, number> }[] }) {
  const max = Math.max(1, ...rows.map((r) => r.total));
  if (!rows.length) return <p className="text-sm text-foreground-secondary">No activity in this range.</p>;
  return (
    <ul className="space-y-1.5">
      {rows.map((r) => (
        <li key={r.label} className="grid grid-cols-[6.5rem_minmax(0,1fr)_2.5rem] items-center gap-3 text-xs">
          <span className="font-mono text-foreground-secondary">{r.label}</span>
          <span className="h-2 overflow-hidden rounded-full bg-background/60" title={Object.entries(r.counts).map(([k, v]) => `${typeLabel[k] ?? k}: ${v}`).join(" · ")}>
            <span className="block h-full rounded-full bg-accent-secondary" style={{ width: `${(100 * r.total) / max}%` }} />
          </span>
          <span className="text-right font-mono text-foreground">{r.total}</span>
        </li>
      ))}
    </ul>
  );
}

/**
 * Private engineering-activity dashboard. Every number comes from activity
 * ingested from GitHub (REST API syncs and webhooks); nothing here is sample data.
 */
export function ActivityDashboard() {
  const [repos, setRepos] = useState<Repository[]>([]);
  const [repoId, setRepoId] = useState<number | null>(null);
  const [preset, setPreset] = useState<Preset>("90");
  const [from, setFrom] = useState(daysAgo(89));
  const [to, setTo] = useState(isoDay(new Date()));
  const [types, setTypes] = useState<Set<string>>(new Set());
  const [period, setPeriod] = useState<Period>("weekly");
  const [data, setData] = useState<ActivitySummary | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [syncing, setSyncing] = useState<number | null>(null);
  const [syncMessage, setSyncMessage] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setData(await adminApi.activity({ repository_id: repoId, from, to, types: [...types] }));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load activity.");
    } finally {
      setLoading(false);
    }
  }, [repoId, from, to, types]);

  useEffect(() => {
    adminApi.repositories().then((r) => setRepos(r.repositories), () => undefined);
  }, []);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- refetch when filters change
    void load();
  }, [load]);

  function choosePreset(p: Preset) {
    setPreset(p);
    if (p !== "custom") {
      setFrom(daysAgo(Number(p) - 1));
      setTo(isoDay(new Date()));
    }
  }

  function toggleType(id: string) {
    setTypes((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  }

  async function sync(id: number, full: boolean) {
    setSyncing(id);
    setSyncMessage(null);
    try {
      const { job_id } = await adminApi.syncActivity(id, full);
      const job = await waitForJob(adminApi.job, job_id);
      setSyncMessage(job.status === "completed" ? "Sync finished." : `Sync ${job.status}${job.error ? `: ${job.error}` : ""}`);
      await load();
    } catch (err) {
      setSyncMessage(err instanceof Error ? err.message : "Sync failed.");
    } finally {
      setSyncing(null);
    }
  }

  const periodRows = useMemo(() => {
    if (!data) return [];
    if (period === "weekly") return data.weekly.map((w) => ({ label: w.week, total: w.total, counts: w.counts })).reverse();
    if (period === "monthly") return data.monthly.map((m) => ({ label: m.month, total: m.total, counts: m.counts })).reverse();
    return data.calendar.weeks
      .flat()
      .filter((d) => d.date >= data.range.from && d.date <= data.range.to)
      .slice(-21)
      .reverse()
      .map((d) => ({ label: d.date, total: d.count, counts: { contributions: d.count } }));
  }, [data, period]);

  const tracked = repos.filter((r) => r.tracking_enabled);
  const syncState = new Map((data?.sync ?? []).map((s) => [s.repository_id, s]));

  return (
    <div className="space-y-8">
      <Panel
        eyebrow="Filters"
        title="Engineering activity"
        actions={
          <span className="inline-flex items-center gap-2 rounded-full border border-status-active/40 px-2.5 py-1 font-mono text-[0.625rem] uppercase tracking-[0.12em] text-spec-predictive-soft">
            <span aria-hidden className="size-1.5 rounded-full bg-status-active" /> Real GitHub data
          </span>
        }
      >
        <div className="grid gap-4 md:grid-cols-[minmax(0,1fr)_minmax(0,1.4fr)]">
          <label className="block text-xs text-foreground-secondary">
            Repository
            <select
              value={repoId ?? ""}
              onChange={(e) => setRepoId(e.target.value ? Number(e.target.value) : null)}
              className={cn(fieldClass, "mt-1.5")}
            >
              <option value="">All repositories</option>
              {repos.map((r) => (
                <option key={r.id} value={r.id}>
                  {r.full_name}
                </option>
              ))}
            </select>
          </label>
          <div className="text-xs text-foreground-secondary">
            Date range
            <div className="mt-1.5 flex flex-wrap items-center gap-2">
              {PRESETS.map((p) => (
                <button
                  key={p.id}
                  type="button"
                  aria-pressed={preset === p.id}
                  onClick={() => choosePreset(p.id)}
                  className={cn(
                    "h-10 rounded-xl border px-3 text-sm transition-colors",
                    preset === p.id ? "border-accent bg-accent/10 text-foreground" : "border-border text-foreground-secondary hover:text-foreground",
                  )}
                >
                  {p.label}
                </button>
              ))}
              {preset === "custom" && (
                <>
                  <input type="date" aria-label="From" value={from} max={to} onChange={(e) => setFrom(e.target.value)} className={cn(fieldClass, "w-auto")} />
                  <input type="date" aria-label="To" value={to} min={from} onChange={(e) => setTo(e.target.value)} className={cn(fieldClass, "w-auto")} />
                </>
              )}
            </div>
          </div>
        </div>
        <fieldset className="mt-4">
          <legend className="text-xs text-foreground-secondary">Activity types {types.size === 0 && "(all)"}</legend>
          <div className="mt-1.5 flex flex-wrap gap-2">
            {TYPES.map((t) => (
              <label
                key={t.id}
                className={cn(
                  "inline-flex cursor-pointer items-center gap-2 rounded-full border px-3 py-1.5 text-xs",
                  types.has(t.id) ? "border-accent bg-accent/10 text-foreground" : "border-border text-foreground-secondary",
                )}
              >
                <input type="checkbox" className="accent-[var(--accent)]" checked={types.has(t.id)} onChange={() => toggleType(t.id)} />
                {t.label}
                {data && <span className="font-mono text-foreground-secondary">{data.totals.by_type[t.id] ?? 0}</span>}
              </label>
            ))}
          </div>
        </fieldset>
      </Panel>

      {error && <ErrorNote>{error}</ErrorNote>}
      {loading && !data && <Spinner label="Loading activity" />}

      {data && (
        <>
          <dl className="grid gap-3 sm:grid-cols-4">
            <Stat label="Events" value={data.totals.events} />
            <Stat label="Contributions" value={data.calendar.total} />
            <Stat label="Active days" value={data.totals.active_days} />
            <Stat label="Repositories" value={data.repositories.length} />
          </dl>

          {data.totals.events === 0 && (
            <p className="rounded-xl border border-dashed border-border px-4 py-3 text-sm text-foreground-secondary">
              No activity ingested for these filters. Run a sync below, or widen the range.
            </p>
          )}

          <Panel eyebrow={`${data.range.from} → ${data.range.to}`} title="Contribution heatmap">
            <ContributionHeatmap calendar={data.calendar} sample={false} />
            <p className="mt-3 text-xs text-foreground-secondary">
              Counts commits, pull requests (opened and merged), issues and releases. CI runs and branch moves are listed below but not counted.
            </p>
          </Panel>

          <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.3fr)]">
            <Panel
              eyebrow="Summary"
              title="Over time"
              actions={
                <div role="group" aria-label="Period" className="flex gap-1">
                  {(["daily", "weekly", "monthly"] as Period[]).map((p) => (
                    <button
                      key={p}
                      type="button"
                      aria-pressed={period === p}
                      onClick={() => setPeriod(p)}
                      className={cn(
                        "rounded-lg px-2.5 py-1 text-xs capitalize",
                        period === p ? "bg-accent/15 text-foreground" : "text-foreground-secondary hover:text-foreground",
                      )}
                    >
                      {p}
                    </button>
                  ))}
                </div>
              }
            >
              <Bars rows={periodRows} />
            </Panel>

            <Panel eyebrow="Latest" title="Recent events">
              {data.recent.length === 0 ? (
                <p className="text-sm text-foreground-secondary">Nothing yet.</p>
              ) : (
                <ul className="max-h-[26rem] divide-y divide-border overflow-y-auto rounded-xl border border-border">
                  {data.recent.map((e) => (
                    <li key={e.id} className="grid gap-1 px-3 py-2.5 text-sm sm:grid-cols-[7.5rem_minmax(0,1fr)_auto] sm:items-baseline sm:gap-3">
                      <span className="font-mono text-[0.6875rem] uppercase tracking-[0.08em] text-foreground-secondary">{typeLabel[e.type] ?? e.type}</span>
                      <span className="min-w-0">
                        <span className="block truncate text-foreground">
                          {e.url ? (
                            <a href={e.url} target="_blank" rel="noopener noreferrer" className="hover:underline">
                              {e.title ?? e.commit_sha?.slice(0, 7) ?? e.type}
                              <ArrowUpRight aria-hidden className="ml-1 inline size-3 text-accent-secondary" />
                            </a>
                          ) : (
                            (e.title ?? e.commit_sha?.slice(0, 7) ?? e.type)
                          )}
                        </span>
                        <span className="block truncate text-xs text-foreground-secondary">
                          {e.repository}
                          {e.branch ? ` · ${e.branch}` : ""}
                          {e.commit_sha ? ` · ${e.commit_sha.slice(0, 7)}` : ""}
                          {e.changed_files ? ` · ${e.changed_files} file(s)` : ""}
                          {e.state ? ` · ${e.state}` : ""}
                          {e.actor ? ` · @${e.actor}` : ""}
                        </span>
                      </span>
                      <span className="text-xs text-foreground-secondary" title={`via ${e.source}`}>
                        {formatDate(e.occurred_at)}
                      </span>
                    </li>
                  ))}
                </ul>
              )}
            </Panel>
          </div>
        </>
      )}

      <Panel eyebrow="Synchronisation" title="Sources">
        <p className="mb-4 text-sm text-foreground-secondary">
          Webhooks record pushes, pull requests, issues, releases and CI runs as they happen. A scheduled incremental sync runs for tracked
          repositories (and a periodic full sync) when the worker is running; a scan is only queued when the default branch actually moved.
        </p>
        {syncMessage && <p className="mb-3 text-sm text-foreground">{syncMessage}</p>}
        {tracked.length === 0 ? (
          <p className="text-sm text-foreground-secondary">No tracked repositories. Enable tracking in the repository console.</p>
        ) : (
          <ul className="divide-y divide-border rounded-xl border border-border">
            {tracked.map((r) => {
              const s = syncState.get(r.id);
              return (
                <li key={r.id} className="flex flex-wrap items-center justify-between gap-3 px-4 py-3">
                  <div className="min-w-0">
                    <p className="truncate text-sm text-foreground">{r.full_name}</p>
                    <p className="text-xs text-foreground-secondary">
                      Last incremental {formatDate(s?.last_incremental_at)} · last full {formatDate(s?.last_full_at)}
                    </p>
                    {s?.last_error && <p className="mt-1 text-xs text-danger">{s.last_error}</p>}
                    {s?.warnings?.map((w) => (
                      <p key={w} className="mt-1 text-xs text-status-pending">
                        {w}
                      </p>
                    ))}
                  </div>
                  <div className="flex items-center gap-2">
                    {syncing === r.id && <StatusBadge status="running" label="syncing" />}
                    <button
                      type="button"
                      disabled={syncing !== null}
                      onClick={() => void sync(r.id, false)}
                      className={buttonStyles({ variant: "secondary", size: "sm", disabled: syncing !== null })}
                    >
                      <RefreshCw aria-hidden className="size-3.5" /> Refresh
                    </button>
                    <button
                      type="button"
                      disabled={syncing !== null}
                      onClick={() => void sync(r.id, true)}
                      className={buttonStyles({ variant: "ghost", size: "sm", disabled: syncing !== null })}
                    >
                      Full sync
                    </button>
                  </div>
                </li>
              );
            })}
          </ul>
        )}
      </Panel>

      <WebhookDeliveries />
    </div>
  );
}
