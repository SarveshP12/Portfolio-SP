"use client";

import { useMemo, useState } from "react";
import { buttonStyles } from "@/components/ui/Button";
import { Badge } from "@/components/ui/Badge";
import { adminApi, formatDate } from "@/lib/admin/api";
import type { RemoteRepository } from "@/types/admin";
import { ErrorNote, Panel, Spinner } from "./primitives";

const MAX_IMPORT = 50;

/** Live list of repositories the GitHub connection can read; select and import. */
export function RepositoryDiscovery({ onImported }: { onImported: () => void }) {
  const [repos, setRepos] = useState<RemoteRepository[] | null>(null);
  const [truncated, setTruncated] = useState(false);
  const [loading, setLoading] = useState(false);
  const [importing, setImporting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [query, setQuery] = useState("");
  const [selected, setSelected] = useState<Set<number>>(new Set());

  async function refresh() {
    setLoading(true);
    setError(null);
    try {
      const data = await adminApi.available();
      setRepos(data.repositories);
      setTruncated(data.truncated);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load repositories.");
    } finally {
      setLoading(false);
    }
  }

  async function importSelected() {
    setImporting(true);
    setError(null);
    setNotice(null);
    try {
      const result = await adminApi.importRepositories([...selected]);
      const failed = result.failed.map((f) => `#${f.github_repo_id}: ${f.error}`).join("; ");
      setNotice(`Imported ${result.imported.length} — first scan started.${failed ? ` Failed: ${failed}` : ""}`);
      setSelected(new Set());
      onImported();
      await refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Import failed.");
    } finally {
      setImporting(false);
    }
  }

  const visible = useMemo(() => {
    const q = query.trim().toLowerCase();
    return (repos ?? []).filter(
      (r) => !q || r.full_name.toLowerCase().includes(q) || (r.description ?? "").toLowerCase().includes(q),
    );
  }, [repos, query]);

  function toggle(id: number) {
    setSelected((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else if (next.size < MAX_IMPORT) next.add(id);
      return next;
    });
  }

  return (
    <Panel
      eyebrow="Discovery"
      title="Available repositories"
      actions={
        <>
          <button type="button" onClick={() => void refresh()} disabled={loading} className={buttonStyles({ variant: "secondary", size: "sm" })}>
            {repos ? "Refresh" : "Load from GitHub"}
          </button>
          <button
            type="button"
            onClick={() => void importSelected()}
            disabled={importing || selected.size === 0}
            className={buttonStyles({ variant: "primary", size: "sm", disabled: importing || selected.size === 0 })}
          >
            Import {selected.size > 0 ? `(${selected.size})` : ""}
          </button>
        </>
      }
    >
      {error && <ErrorNote className="mb-4">{error}</ErrorNote>}
      {notice && <p role="status" className="mb-4 text-sm text-foreground-secondary">{notice}</p>}
      {loading && <Spinner label="Fetching repositories from GitHub" />}
      {!loading && repos === null && (
        <p className="text-sm text-foreground-secondary">
          Lists every repository this connection can read. With a GitHub App, that is the repositories you installed the app on.
        </p>
      )}
      {!loading && repos !== null && (
        <>
          <label className="block">
            <span className="sr-only">Filter repositories</span>
            <input
              type="search"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Filter by name or description"
              className="h-10 w-full rounded-xl border border-border bg-background/60 px-3 text-sm text-foreground placeholder:text-foreground-secondary/70 focus:border-accent focus:outline-none"
            />
          </label>
          {truncated && <p className="mt-2 text-xs text-foreground-secondary">Showing the first {repos.length} repositories (discovery limit).</p>}
          <ul className="mt-4 max-h-[28rem] divide-y divide-border overflow-y-auto rounded-xl border border-border">
            {visible.length === 0 && <li className="px-4 py-6 text-sm text-foreground-secondary">No repositories match.</li>}
            {visible.map((r) => {
              const imported = r.imported_repository_id !== null;
              return (
                <li key={r.github_repo_id} className="flex items-start gap-3 px-4 py-3">
                  <input
                    type="checkbox"
                    aria-label={`Select ${r.full_name}`}
                    className="mt-1 size-4 accent-[var(--accent)]"
                    checked={selected.has(r.github_repo_id)}
                    disabled={imported}
                    onChange={() => toggle(r.github_repo_id)}
                  />
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="truncate font-medium text-foreground">{r.full_name}</span>
                      <Badge>{r.visibility}</Badge>
                      {r.is_fork && <Badge>fork</Badge>}
                      {r.is_archived && <Badge>archived</Badge>}
                      {imported && <Badge tone="accent">imported</Badge>}
                    </div>
                    {r.description && <p className="mt-1 line-clamp-2 text-sm text-foreground-secondary">{r.description}</p>}
                    <p className="mt-1 font-mono text-[0.6875rem] text-foreground-secondary">
                      {[r.language, r.default_branch && `⎇ ${r.default_branch}`, `★ ${r.stargazers_count}`, `forks ${r.forks_count}`, `updated ${formatDate(r.updated_at)}`]
                        .filter(Boolean)
                        .join(" · ")}
                    </p>
                  </div>
                </li>
              );
            })}
          </ul>
        </>
      )}
    </Panel>
  );
}
