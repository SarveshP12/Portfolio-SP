"use client";

import { useEffect, useState } from "react";
import { adminApi, formatBytes } from "@/lib/admin/api";
import type { TreeListing } from "@/types/admin";
import { cn } from "@/lib/utils";
import { ErrorNote, Spinner } from "./primitives";

/** Lazily-loaded directory tree of the latest scan. File contents are never shown. */
export function FileExplorer({ repositoryId, scanKey }: { repositoryId: number; scanKey: string }) {
  return (
    <div className="rounded-xl border border-border bg-background/40 p-2 font-mono text-[0.8125rem]">
      <Directory repositoryId={repositoryId} path="" depth={0} scanKey={scanKey} />
    </div>
  );
}

function Directory({ repositoryId, path, depth, scanKey }: { repositoryId: number; path: string; depth: number; scanKey: string }) {
  const [listing, setListing] = useState<TreeListing | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    adminApi
      .tree(repositoryId, path)
      .then((data) => !cancelled && setListing(data))
      .catch((err: unknown) => !cancelled && setError(err instanceof Error ? err.message : "Could not load."));
    return () => {
      cancelled = true;
    };
  }, [repositoryId, path, scanKey]);

  if (error) return <ErrorNote className="m-2">{error}</ErrorNote>;
  if (!listing) return <div className="px-2 py-1"><Spinner /></div>;
  if (depth === 0 && listing.directories.length === 0 && listing.files.length === 0) {
    return <p className="px-2 py-2 font-sans text-sm text-foreground-secondary">No files recorded yet — run a sync.</p>;
  }

  return (
    <ul role={depth === 0 ? "tree" : "group"} aria-label={depth === 0 ? "Repository files" : undefined}>
      {listing.directories.map((d) => (
        <DirectoryNode key={d.path} repositoryId={repositoryId} dir={d} depth={depth} scanKey={scanKey} />
      ))}
      {listing.files.map((f) => (
        <li
          key={f.path}
          role="treeitem"
          aria-selected={false}
          className="flex items-center gap-2 rounded-md px-2 py-1 hover:bg-surface"
          style={{ paddingLeft: `${depth * 1.1 + 1.6}rem` }}
          title={f.exclusion_reason ? `Excluded: ${f.exclusion_reason}` : f.path}
        >
          <span className={cn("truncate", f.is_excluded ? "text-foreground-secondary/60 line-through decoration-danger/50" : "text-foreground")}>
            {f.name}
          </span>
          <span className="ml-auto flex shrink-0 items-center gap-2 text-[0.6875rem] text-foreground-secondary">
            {f.inspected && <span className="text-accent-secondary" title="Parsed during the scan">parsed</span>}
            {f.is_excluded && <span className="text-danger/90">{f.category === "sensitive" ? "secret-excluded" : "excluded"}</span>}
            <span className="hidden sm:inline">{f.category}</span>
            <span className="w-16 text-right">{formatBytes(f.size_bytes)}</span>
          </span>
        </li>
      ))}
    </ul>
  );
}

function DirectoryNode({
  repositoryId,
  dir,
  depth,
  scanKey,
}: {
  repositoryId: number;
  dir: { path: string; name: string; file_count: number };
  depth: number;
  scanKey: string;
}) {
  const [open, setOpen] = useState(false);
  return (
    <li role="treeitem" aria-expanded={open} aria-selected={false}>
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        className="flex w-full items-center gap-2 rounded-md px-2 py-1 text-left hover:bg-surface focus-visible:outline focus-visible:outline-2 focus-visible:outline-[var(--focus-ring)]"
        style={{ paddingLeft: `${depth * 1.1 + 0.5}rem` }}
      >
        <span aria-hidden className={cn("inline-block w-3 text-foreground-secondary transition-transform", open && "rotate-90")}>›</span>
        <span className="text-accent-secondary">{dir.name}/</span>
        <span className="ml-auto text-[0.6875rem] text-foreground-secondary">{dir.file_count} files</span>
      </button>
      {open && <Directory repositoryId={repositoryId} path={dir.path} depth={depth + 1} scanKey={scanKey} />}
    </li>
  );
}
