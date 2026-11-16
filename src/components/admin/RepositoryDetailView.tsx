"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { buttonStyles } from "@/components/ui/Button";
import { Badge } from "@/components/ui/Badge";
import { ApiError, adminApi, formatDate, isActive } from "@/lib/admin/api";
import type { Dependency, Me, RepositoryDetail, Scan } from "@/types/admin";
import { DocumentationPanel } from "./DocumentationPanel";
import { FileExplorer } from "./FileExplorer";
import { ErrorNote, Panel, Spinner, Stat, StatusBadge } from "./primitives";
import { ProfileOverview } from "./ProfileOverview";
import { ScanHistory } from "./ScanHistory";

const POLL_MS = 3000;

export function RepositoryDetailView({ id }: { id: number }) {
  const [me, setMe] = useState<Me | null>(null);
  const [detail, setDetail] = useState<RepositoryDetail | null>(null);
  const [scans, setScans] = useState<Scan[]>([]);
  const [deps, setDeps] = useState<Dependency[] | null>(null);
  const [error, setError] = useState<{ status: number; message: string } | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    try {
      const [who, d, s, dep] = await Promise.all([adminApi.me(), adminApi.repository(id), adminApi.scans(id), adminApi.dependencies(id)]);
      setMe(who);
      setDetail(d);
      setScans(s.scans);
      setDeps(dep.dependencies);
      setError(null);
    } catch (err) {
      setError({ status: err instanceof ApiError ? err.status : 0, message: err instanceof Error ? err.message : "Failed to load." });
    }
  }, [id]);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- initial fetch on mount
    void load();
  }, [load]);

  const active = detail ? isActive(detail.repository.sync_status) : false;
  useEffect(() => {
    if (!active) return;
    const t = window.setInterval(() => void load(), POLL_MS);
    return () => window.clearInterval(t);
  }, [active, load]);

  if (error?.status === 401) {
    return (
      <PlaceholderLink message="Your session has ended." />
    );
  }
  if (error) return <ErrorNote>{error.message}</ErrorNote>;
  if (!detail || !me) return <Spinner />;

  const { repository: r, metadata: meta, profile } = detail;
  const isAdmin = me.role === "admin";

  async function act(fn: () => Promise<unknown>) {
    setBusy(true);
    setActionError(null);
    try {
      await fn();
      await load();
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Action failed.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-8">
      <div className="flex flex-wrap items-center gap-3">
        <Link href="/admin" className="text-sm text-foreground-secondary hover:text-foreground">← All repositories</Link>
        <span className="ml-auto flex flex-wrap gap-2">
          <a href={r.html_url} target="_blank" rel="noopener noreferrer" className={buttonStyles({ variant: "ghost", size: "sm" })}>
            Open on GitHub ↗
          </a>
          {isAdmin && (
            <>
              {r.portfolio_eligible && (
                <button
                  type="button"
                  disabled={busy}
                  className={buttonStyles({ variant: "secondary", size: "sm" })}
                  onClick={() => void act(() => adminApi.setPortfolio(r.id, !r.show_on_portfolio))}
                >
                  {r.show_on_portfolio ? "Hide from homepage" : "Show on homepage"}
                </button>
              )}
              <button
                type="button"
                disabled={busy}
                className={buttonStyles({ variant: "secondary", size: "sm" })}
                onClick={() => void act(() => adminApi.setTracking(r.id, !r.tracking_enabled))}
              >
                {r.tracking_enabled ? "Disable tracking" : "Enable tracking"}
              </button>
              <button
                type="button"
                disabled={busy || active}
                className={buttonStyles({ variant: "primary", size: "sm", disabled: busy || active })}
                onClick={() => void act(() => adminApi.sync(r.id))}
              >
                {active ? "Syncing…" : "Sync now"}
              </button>
            </>
          )}
        </span>
      </div>

      {actionError && <ErrorNote>{actionError}</ErrorNote>}
      {r.last_sync_error && <ErrorNote title="Last sync failed">{r.last_sync_error}</ErrorNote>}

      <Panel eyebrow={r.owner_login} title={r.name}>
        {r.description && <p className="max-w-3xl text-foreground-secondary">{r.description}</p>}
        <div className="mt-4 flex flex-wrap gap-2">
          <StatusBadge status={r.sync_status} label={`sync ${r.sync_status}`} />
          <StatusBadge status={r.connection_status} />
          <Badge>{r.visibility}</Badge>
          {!r.tracking_enabled && <Badge tone="placeholder">not tracked</Badge>}
          <Badge tone={r.portfolio_eligible && r.show_on_portfolio ? "accent" : "placeholder"}>
            {r.portfolio_eligible ? (r.show_on_portfolio ? "on homepage" : "hidden from homepage") : "private — never public"}
          </Badge>
          {r.is_fork && <Badge>fork</Badge>}
          {r.is_archived && <Badge>archived</Badge>}
          {r.topics.map((t) => (
            <Badge key={t} tone="accent">{t}</Badge>
          ))}
        </div>
        <dl className="mt-5 grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
          <Stat label="Default branch" value={r.default_branch ?? "—"} />
          <Stat label="Branches" value={detail.branch_count} />
          <Stat label="Stars · Forks" value={`${r.stargazers_count} · ${r.forks_count}`} />
          <Stat label="License" value={meta?.license ?? "—"} />
          <Stat label="Last push" value={formatDate(r.pushed_at)} />
          <Stat label="Last successful sync" value={formatDate(r.last_successful_sync_at)} />
        </dl>
        {meta && (
          <div className="mt-5 grid gap-4 text-sm text-foreground-secondary sm:grid-cols-3">
            <p>
              <span className="text-foreground">Tags:</span>{" "}
              {meta.tags.length ? meta.tags.slice(0, 8).map((t) => t.name).join(", ") + (meta.tags.length > 8 ? ` +${meta.tags.length - 8}` : "") : "none"}
            </p>
            <p>
              <span className="text-foreground">Releases:</span>{" "}
              {meta.releases.length ? meta.releases.slice(0, 4).map((x) => x.tag ?? x.name).join(", ") : "none"}
            </p>
            <p>
              <span className="text-foreground">Contributors:</span>{" "}
              {meta.contributors.length ? meta.contributors.slice(0, 6).map((c) => `@${c.login}`).join(", ") : "not available"}
            </p>
          </div>
        )}
      </Panel>

      <Panel eyebrow="Repository intelligence" title="Detected stack">
        {profile ? (
          <ProfileOverview profile={profile} dependencies={deps} />
        ) : (
          <p className="text-sm text-foreground-secondary">{active ? "First scan in progress…" : "No successful scan yet."}</p>
        )}
      </Panel>

      <DocumentationPanel
        repositoryId={r.id}
        repoFullName={r.full_name}
        isAdmin={isAdmin}
        canGenerate={Boolean(r.last_successful_sync_at) && r.connection_status === "connected"}
        portfolioEligible={r.portfolio_eligible}
      />

      <div className="grid gap-8 lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
        <Panel eyebrow={meta?.head_commit_sha ? `@ ${meta.head_commit_sha.slice(0, 7)}` : "Structure"} title="Files">
          <FileExplorer repositoryId={r.id} scanKey={meta?.head_commit_sha ?? String(detail.latest_scan?.id ?? 0)} />
        </Panel>
        <Panel eyebrow="History" title="Scans">
          <ScanHistory scans={scans} />
        </Panel>
      </div>
    </div>
  );
}

function PlaceholderLink({ message }: { message: string }) {
  return (
    <ErrorNote title="Signed out">
      {message}{" "}
      <Link href="/admin" className="text-accent-secondary underline">
        Sign in again
      </Link>
    </ErrorNote>
  );
}
