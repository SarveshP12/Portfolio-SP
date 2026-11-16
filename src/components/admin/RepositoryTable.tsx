"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { buttonStyles } from "@/components/ui/Button";
import { adminApi, formatDate, isActive } from "@/lib/admin/api";
import type { Repository } from "@/types/admin";
import { ErrorNote, Panel, Spinner, StatusBadge } from "./primitives";

const POLL_MS = 3000;

/** Imported repositories: tracking toggle, manual sync, status. */
export function RepositoryTable({ isAdmin, refreshKey }: { isAdmin: boolean; refreshKey: number }) {
  const [repos, setRepos] = useState<Repository[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [pending, setPending] = useState<number | null>(null);

  const load = useCallback(async () => {
    try {
      setRepos((await adminApi.repositories()).repositories);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load repositories.");
    }
  }, []);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- fetch on mount / after import
    void load();
  }, [load, refreshKey]);

  const anyActive = repos?.some((r) => isActive(r.sync_status)) ?? false;
  useEffect(() => {
    if (!anyActive) return;
    const t = window.setInterval(() => void load(), POLL_MS);
    return () => window.clearInterval(t);
  }, [anyActive, load]);

  async function act(id: number, fn: () => Promise<unknown>) {
    setPending(id);
    setError(null);
    try {
      await fn();
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Action failed.");
    } finally {
      setPending(null);
    }
  }

  return (
    <Panel eyebrow="Registry" title="Imported repositories">
      {error && <ErrorNote className="mb-4">{error}</ErrorNote>}
      {repos === null && !error && <Spinner />}
      {repos?.length === 0 && (
        <p className="text-sm text-foreground-secondary">No repositories imported yet{isAdmin ? " — select some below." : "."}</p>
      )}
      {repos && repos.length > 0 && (
        <div className="-mx-5 overflow-x-auto sm:mx-0">
          <table className="w-full min-w-[52rem] text-left text-sm">
            <thead className="font-mono text-[0.6875rem] uppercase tracking-[0.12em] text-foreground-secondary">
              <tr className="border-b border-border">
                <th scope="col" className="px-3 py-2 font-normal">Repository</th>
                <th scope="col" className="px-3 py-2 font-normal">Sync</th>
                <th scope="col" className="px-3 py-2 font-normal">Last successful sync</th>
                <th scope="col" className="px-3 py-2 font-normal">Tracking</th>
                <th scope="col" className="px-3 py-2 font-normal">Portfolio</th>
                <th scope="col" className="px-3 py-2 font-normal"><span className="sr-only">Actions</span></th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {repos.map((r) => (
                <tr key={r.id} className="align-top">
                  <td className="px-3 py-3">
                    <Link href={`/admin/repositories/${r.id}`} className="font-medium text-foreground hover:text-accent-secondary">
                      {r.full_name}
                    </Link>
                    <p className="mt-0.5 font-mono text-[0.6875rem] text-foreground-secondary">
                      {r.visibility} · ⎇ {r.default_branch ?? "—"}
                      {r.connection_status !== "connected" && <> · <span className="text-danger">{r.connection_status}</span></>}
                    </p>
                    {r.last_sync_error && <p className="mt-1 max-w-md text-xs text-danger/90">{r.last_sync_error}</p>}
                  </td>
                  <td className="px-3 py-3"><StatusBadge status={r.sync_status} /></td>
                  <td className="px-3 py-3 text-foreground-secondary">{formatDate(r.last_successful_sync_at)}</td>
                  <td className="px-3 py-3">
                    {isAdmin ? (
                      <label className="inline-flex cursor-pointer items-center gap-2 text-foreground-secondary">
                        <input
                          type="checkbox"
                          className="size-4 accent-[var(--accent)]"
                          checked={r.tracking_enabled}
                          disabled={pending === r.id}
                          onChange={(e) => void act(r.id, () => adminApi.setTracking(r.id, e.target.checked))}
                        />
                        {r.tracking_enabled ? "On" : "Off"}
                      </label>
                    ) : (
                      <span className="text-foreground-secondary">{r.tracking_enabled ? "On" : "Off"}</span>
                    )}
                  </td>
                  <td className="px-3 py-3">
                    {!r.portfolio_eligible ? (
                      <span className="text-xs text-foreground-secondary" title="Private repositories are never shown publicly">
                        Private — hidden
                      </span>
                    ) : isAdmin ? (
                      <label className="inline-flex cursor-pointer items-center gap-2 text-foreground-secondary">
                        <input
                          type="checkbox"
                          className="size-4 accent-[var(--accent)]"
                          checked={r.show_on_portfolio}
                          disabled={pending === r.id}
                          onChange={(e) => void act(r.id, () => adminApi.setPortfolio(r.id, e.target.checked))}
                        />
                        {r.show_on_portfolio ? "Shown" : "Hidden"}
                      </label>
                    ) : (
                      <span className="text-foreground-secondary">{r.show_on_portfolio ? "Shown" : "Hidden"}</span>
                    )}
                  </td>
                  <td className="px-3 py-3 text-right">
                    {isAdmin && (
                      <button
                        type="button"
                        className={buttonStyles({ variant: "secondary", size: "sm" })}
                        disabled={pending === r.id || isActive(r.sync_status)}
                        onClick={() => void act(r.id, () => adminApi.sync(r.id))}
                      >
                        {isActive(r.sync_status) ? "Syncing…" : "Sync now"}
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <p className="mt-4 text-xs text-foreground-secondary">
        Repositories marked “Shown” appear in the From GitHub section of the homepage (updates within about a minute).
        Tracked repositories re-scan automatically on pushes to their default branch when the GitHub webhook is configured.
      </p>
    </Panel>
  );
}
