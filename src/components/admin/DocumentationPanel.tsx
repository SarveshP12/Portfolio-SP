"use client";

import { useCallback, useEffect, useState } from "react";
import { buttonStyles } from "@/components/ui/Button";
import { Badge } from "@/components/ui/Badge";
import { ClassificationLegend, DocumentationSectionView } from "@/components/documentation/DocumentationView";
import { adminApi, formatDate, isActive, markdownUrl, type GraphSummary } from "@/lib/admin/api";
import { cn } from "@/lib/utils";
import type { DocSection, DocVersionSummary } from "@/types/documentation";
import { ErrorNote, Panel, Spinner, StatusBadge } from "./primitives";

const POLL_MS = 3000;
const APPROVAL_STATUS: Record<DocVersionSummary["approval_status"], string> = {
  draft: "never",
  approved: "queued",
  published: "succeeded",
  superseded: "disconnected",
  rejected: "failed",
};

/**
 * Generated technical documentation for one repository: versions, change
 * detection, evidence-backed sections and the approve → publish workflow.
 */
export function DocumentationPanel({
  repositoryId,
  repoFullName,
  isAdmin,
  canGenerate,
  portfolioEligible,
}: {
  repositoryId: number;
  repoFullName: string;
  isAdmin: boolean;
  canGenerate: boolean;
  portfolioEligible: boolean;
}) {
  const [versions, setVersions] = useState<DocVersionSummary[] | null>(null);
  const [llm, setLlm] = useState<string | null>(null);
  const [selected, setSelected] = useState<number | null>(null);
  const [sections, setSections] = useState<DocSection[] | null>(null);
  const [graph, setGraph] = useState<GraphSummary | null>(null);
  const [activeSection, setActiveSection] = useState("overview");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    try {
      const [v, g] = await Promise.all([adminApi.docVersions(repositoryId), adminApi.graph(repositoryId)]);
      setVersions(v.versions);
      setLlm(v.llm_provider);
      setGraph(g);
      setSelected((cur) => cur ?? v.versions.find((x) => !isActive(x.status))?.id ?? null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load documentation.");
    }
  }, [repositoryId]);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- fetch on mount
    void load();
  }, [load]);

  const running = versions?.some((v) => isActive(v.status)) ?? false;
  useEffect(() => {
    if (!running) return;
    const t = window.setInterval(() => void load(), POLL_MS);
    return () => window.clearInterval(t);
  }, [running, load]);

  useEffect(() => {
    if (selected == null) return;
    let cancelled = false;
    adminApi
      .docVersion(selected)
      .then((d) => {
        if (!cancelled) setSections(d.sections);
      })
      .catch((err: unknown) => !cancelled && setError(err instanceof Error ? err.message : "Could not load version."));
    return () => {
      cancelled = true;
    };
  }, [selected, versions]);

  async function act(fn: () => Promise<unknown>) {
    setBusy(true);
    setError(null);
    try {
      await fn();
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Action failed.");
    } finally {
      setBusy(false);
    }
  }

  const current = versions?.find((v) => v.id === selected) ?? null;
  const visibleSections = sections?.filter((s) => s.status !== "skipped") ?? [];
  const section = visibleSections.find((s) => s.key === activeSection) ?? visibleSections[0];

  return (
    <Panel
      eyebrow="Repository intelligence"
      title="Technical documentation"
      actions={
        isAdmin && (
          <button
            type="button"
            disabled={busy || running || !canGenerate}
            className={buttonStyles({ variant: "primary", size: "sm", disabled: busy || running || !canGenerate })}
            onClick={() =>
              void act(async () => {
                const r = await adminApi.generateDocs(repositoryId);
                setSelected(r.version.id);
              })
            }
            title={canGenerate ? undefined : "Sync the repository successfully first"}
          >
            {running ? "Generating…" : versions?.length ? "Regenerate" : "Generate documentation"}
          </button>
        )
      }
    >
      <p className="text-sm text-foreground-secondary">
        Built from static analysis of the source (Python AST, Tree-sitter) at a specific commit.{" "}
        {llm ? (
          <>Narrative text is written by <span className="font-mono text-foreground">{llm}</span> from the extracted evidence only.</>
        ) : (
          <>No LLM is configured, so documentation is generated from static analysis alone (set <code className="font-mono">LLM_PROVIDER</code> to add narrative).</>
        )}{" "}
        Unchanged sections are reused between versions.
      </p>

      {graph?.analysis && (
        <dl className="mt-4 flex flex-wrap gap-x-5 gap-y-1 font-mono text-[0.6875rem] text-foreground-secondary">
          <div>
            <dt className="inline">graph </dt>
            <dd className="inline text-foreground">
              {Object.values(graph.counts.nodes).reduce((a, b) => a + b, 0)} nodes · {Object.values(graph.counts.edges).reduce((a, b) => a + b, 0)} edges
            </dd>
          </div>
          {Object.entries(graph.counts.edges).map(([k, n]) => (
            <div key={k}>
              <dt className="inline">{k} </dt>
              <dd className="inline text-foreground">{n}</dd>
            </div>
          ))}
          <div>
            <dt className="inline">files </dt>
            <dd className="inline text-foreground">
              {graph.analysis.files_analysed} parsed · {graph.analysis.files_reused} cached
            </dd>
          </div>
        </dl>
      )}

      {error && <ErrorNote className="mt-4">{error}</ErrorNote>}
      {versions === null && !error && <div className="mt-4"><Spinner /></div>}
      {versions?.length === 0 && <p className="mt-4 text-sm text-foreground-secondary">No documentation generated yet.</p>}

      {versions && versions.length > 0 && (
        <div className="mt-6 grid gap-6 lg:grid-cols-[16rem_minmax(0,1fr)]">
          <ol className="space-y-2" aria-label="Documentation versions">
            {versions.map((v) => (
              <li key={v.id}>
                <button
                  type="button"
                  onClick={() => setSelected(v.id)}
                  aria-current={v.id === selected ? "true" : undefined}
                  className={cn(
                    "w-full rounded-xl border px-3 py-2 text-left transition-colors",
                    v.id === selected ? "border-accent/60 bg-accent/5" : "border-border hover:border-foreground/30",
                  )}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono text-sm text-foreground">v{v.version_number}</span>
                    <StatusBadge status={v.status === "partial" ? "queued" : v.status} label={v.status} />
                  </div>
                  <p className="mt-1 font-mono text-[0.6875rem] text-foreground-secondary">
                    {v.commit_sha ? v.commit_sha.slice(0, 7) : "—"} · {v.trigger} · {formatDate(v.created_at)}
                  </p>
                  {v.status !== "queued" && v.status !== "running" && (
                    <p className="mt-0.5 text-[0.6875rem] text-foreground-secondary">
                      {v.changed_files.base_version
                        ? `${v.changed_files.added + v.changed_files.modified + v.changed_files.removed} changed file(s) since v${v.changed_files.base_version} · `
                        : "initial · "}
                      {v.sections_regenerated} regenerated, {v.sections_reused} reused
                    </p>
                  )}
                  <span className="mt-1 inline-block">
                    <StatusBadge status={APPROVAL_STATUS[v.approval_status]} label={v.approval_status} />
                  </span>
                </button>
              </li>
            ))}
          </ol>

          <div className="min-w-0">
            {current && (
              <div className="flex flex-wrap items-center gap-2">
                {current.error && <ErrorNote title="Generation failed" className="w-full">{current.error}</ErrorNote>}
                {isAdmin && (current.status === "succeeded" || current.status === "partial") && (
                  <>
                    {(current.approval_status === "draft" || current.approval_status === "rejected" || current.approval_status === "superseded") && (
                      <button type="button" disabled={busy} className={buttonStyles({ variant: "secondary", size: "sm" })}
                        onClick={() => void act(() => adminApi.docAction(current.id, "approve"))}>
                        Approve
                      </button>
                    )}
                    {current.approval_status === "approved" && (
                      <button type="button" disabled={busy} className={buttonStyles({ variant: "primary", size: "sm" })}
                        onClick={() => void act(() => adminApi.docAction(current.id, "publish"))}
                        title={portfolioEligible ? "Show on the project page" : "Private repositories are never shown publicly"}>
                        Publish
                      </button>
                    )}
                    {current.approval_status === "published" && (
                      <button type="button" disabled={busy} className={buttonStyles({ variant: "secondary", size: "sm" })}
                        onClick={() => void act(() => adminApi.docAction(current.id, "unpublish"))}>
                        Unpublish
                      </button>
                    )}
                    {current.approval_status !== "published" && current.approval_status !== "rejected" && (
                      <button type="button" disabled={busy} className={buttonStyles({ variant: "ghost", size: "sm" })}
                        onClick={() => void act(() => adminApi.docAction(current.id, "reject"))}>
                        Reject
                      </button>
                    )}
                  </>
                )}
                {current.status !== "queued" && current.status !== "running" && !current.error && (
                  <a href={markdownUrl(current.id)} className={buttonStyles({ variant: "ghost", size: "sm" })}>
                    Download Markdown
                  </a>
                )}
                {current.approval_status === "published" && !portfolioEligible && (
                  <Badge tone="placeholder">private repository — not shown publicly</Badge>
                )}
              </div>
            )}
            {current?.changed_files.sample.length ? (
              <details className="mt-3 text-xs text-foreground-secondary">
                <summary className="cursor-pointer">Changed files since v{current.changed_files.base_version}</summary>
                <ul className="mt-1 font-mono">
                  {current.changed_files.sample.map((p) => (
                    <li key={p}>{p}</li>
                  ))}
                </ul>
              </details>
            ) : null}
            {current && current.warnings.length > 0 && (
              <details className="mt-2 text-xs text-foreground-secondary">
                <summary className="cursor-pointer">{current.warnings.length} warning(s)</summary>
                <ul className="mt-1 list-disc pl-5">
                  {current.warnings.map((w, i) => (
                    <li key={i}>{w}</li>
                  ))}
                </ul>
              </details>
            )}

            {current && isActive(current.status) && <div className="mt-6"><Spinner label="Analysing the repository and generating documentation" /></div>}

            {sections && section && !isActive(current?.status ?? "") && (
              <div className="mt-5">
                <div role="tablist" aria-label="Documentation sections" className="flex flex-wrap gap-1 border-b border-border">
                  {visibleSections.map((s) => (
                    <button
                      key={s.key}
                      role="tab"
                      type="button"
                      aria-selected={s.key === section.key}
                      onClick={() => setActiveSection(s.key)}
                      className={cn(
                        "-mb-px border-b-2 px-3 py-2 text-sm transition-colors",
                        s.key === section.key ? "border-accent text-foreground" : "border-transparent text-foreground-secondary hover:text-foreground",
                      )}
                    >
                      {s.title.replace(" documentation", "")}
                      {s.status === "reused" && <span className="ml-1 font-mono text-[0.625rem] text-foreground-secondary">reused</span>}
                      {s.status === "partial" && <span className="ml-1 font-mono text-[0.625rem] text-status-pending">partial</span>}
                    </button>
                  ))}
                </div>
                <div role="tabpanel" className="mt-5 space-y-4">
                  <ClassificationLegend />
                  {section.error && <ErrorNote title="Section partially generated">{section.error}</ErrorNote>}
                  {section.warnings && section.warnings.length > 0 && (
                    <ul className="list-disc pl-5 text-xs text-foreground-secondary">
                      {section.warnings.map((w, i) => (
                        <li key={i}>{w}</li>
                      ))}
                    </ul>
                  )}
                  <p className="font-mono text-[0.6875rem] text-foreground-secondary">
                    {section.claims.length} claim(s) · generator {section.generator ?? "—"} · {section.source_files ?? 0} source file(s) cited
                  </p>
                  <DocumentationSectionView section={section} repo={repoFullName} showOrigin />
                </div>
              </div>
            )}
          </div>
        </div>
      )}
    </Panel>
  );
}
