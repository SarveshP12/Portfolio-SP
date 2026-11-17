import type { ReactNode } from "react";
import { MermaidDiagram } from "@/components/case-study/MermaidDiagram";
import { cn } from "@/lib/utils";
import { SUBSECTIONS, type Classification, type DocClaim, type DocEvidence, type DocSection } from "@/types/documentation";

/**
 * Renders evidence-backed documentation. Every claim shows its classification
 * and confidence, and links each piece of evidence to the exact file and line
 * range on GitHub at the documented commit. Works in server and client trees.
 */

const CLASS_STYLE: Record<Classification, { label: string; className: string }> = {
  verified: { label: "Verified", className: "border-status-active/40 text-status-active" },
  inferred: { label: "Inferred", className: "border-status-pending/40 text-status-pending" },
  missing: { label: "Not found", className: "border-dashed border-border text-foreground-secondary" },
  unverifiable: { label: "Unverified", className: "border-danger/40 text-danger" },
};

const TABLE_KINDS = new Set(["endpoint", "entity", "dependency", "env_var"]);
const PAGE_LIMIT: Record<string, number> = { directory: 24, symbol: 30, dependency: 60, module: 15 };

export function evidenceHref(e: DocEvidence, repoFullName: string): string | null {
  if (!e.path || !e.commit_sha || e.path === ".") return null;
  let anchor = "";
  if (e.start_line && e.cell == null) {
    anchor = `#L${e.start_line}` + (e.end_line && e.end_line !== e.start_line ? `-L${e.end_line}` : "");
  }
  return `https://github.com/${repoFullName}/blob/${e.commit_sha}/${e.path}${anchor}`;
}

function evidenceLabel(e: DocEvidence): string {
  if (!e.path) return "GitHub metadata";
  let label = e.path;
  if (e.cell != null) label += ` · cell ${e.cell}`;
  if (e.start_line) label += `:${e.start_line}` + (e.end_line && e.end_line !== e.start_line ? `–${e.end_line}` : "");
  return label;
}

function ClassBadge({ c }: { c: DocClaim }) {
  const s = CLASS_STYLE[c.classification];
  return (
    <span
      title={`${s.label} · ${c.confidence} confidence${c.origin === "llm" ? " · written by the model from cited evidence" : ""}`}
      className={cn("inline-flex shrink-0 items-center gap-1 rounded-full border px-1.5 py-px font-mono text-[0.5625rem] uppercase tracking-[0.1em]", s.className)}
    >
      {s.label}
      {c.classification !== "missing" && <span className="normal-case tracking-normal opacity-70">· {c.confidence}</span>}
    </span>
  );
}

function Evidence({ c, repo, max = 3 }: { c: DocClaim; repo: string; max?: number }) {
  if (c.evidence.length === 0) return null;
  return (
    <span className="mt-1 flex flex-wrap gap-x-3 gap-y-0.5 font-mono text-[0.6875rem] text-foreground-secondary">
      {c.evidence.slice(0, max).map((e) => {
        const href = evidenceHref(e, repo);
        const label = evidenceLabel(e);
        return href ? (
          <a key={e.fact_id} href={href} target="_blank" rel="noopener noreferrer" className="underline decoration-border underline-offset-2 hover:text-accent-secondary">
            {label}
          </a>
        ) : (
          <span key={e.fact_id}>{label}</span>
        );
      })}
      {c.evidence.length > max && <span>+{c.evidence.length - max} more</span>}
    </span>
  );
}

/** Light inline formatting: `code` spans only. */
function Rich({ text }: { text: string }) {
  const parts = text.split(/(`[^`]+`)/g);
  return (
    <>
      {parts.map((p, i) =>
        p.startsWith("`") && p.endsWith("`") ? (
          <code key={i} className="rounded bg-background/60 px-1 font-mono text-[0.85em] text-foreground">
            {p.slice(1, -1)}
          </code>
        ) : (
          <span key={i}>{p}</span>
        ),
      )}
    </>
  );
}

function DiagramClaim({ c, repo }: { c: DocClaim; repo: string }) {
  return (
    <li className="space-y-2 rounded-lg bg-background/30 px-3 py-3" data-diagram={c.subsection_key}>
      <div className="flex items-start gap-2">
        <ClassBadge c={c} />
        <p className="min-w-0 flex-1 text-sm leading-relaxed text-foreground/90">
          <Rich text={c.text} />
        </p>
      </div>
      <MermaidDiagram code={String(c.data.mermaid)} label={c.text} />
      <Evidence c={c} repo={repo} />
    </li>
  );
}

function Statement({ c, repo, showOrigin }: { c: DocClaim; repo: string; showOrigin: boolean }) {
  if (c.kind === "diagram" && typeof c.data.mermaid === "string" && c.data.mermaid) return <DiagramClaim c={c} repo={repo} />;
  return (
    <li className={cn("rounded-lg px-3 py-2", c.classification === "missing" ? "border border-dashed border-border" : "bg-background/30")}>
      <div className="flex items-start gap-2">
        <ClassBadge c={c} />
        <p className={cn("min-w-0 flex-1 text-sm leading-relaxed", c.classification === "missing" ? "text-foreground-secondary" : "text-foreground/90")}>
          <Rich text={c.text} />
          {showOrigin && c.origin === "llm" && <span className="ml-2 font-mono text-[0.625rem] uppercase text-accent-secondary">model</span>}
        </p>
      </div>
      <Evidence c={c} repo={repo} />
    </li>
  );
}

function Table({ head, rows }: { head: string[]; rows: ReactNode[][] }) {
  return (
    <div className="-mx-1 overflow-x-auto">
      <table className="w-full min-w-[36rem] text-left text-xs">
        <thead className="font-mono text-[0.625rem] uppercase tracking-[0.12em] text-foreground-secondary">
          <tr className="border-b border-border">
            {head.map((h) => (
              <th key={h} scope="col" className="px-2 py-1.5 font-normal">
                {h}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-border/70">
          {rows.map((r, i) => (
            <tr key={i} className="align-top">
              {r.map((cell, j) => (
                <td key={j} className="px-2 py-1.5">
                  {cell}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function EvidenceCell({ c, repo }: { c: DocClaim; repo: string }) {
  const e = c.evidence[0];
  if (!e) return null;
  const href = evidenceHref(e, repo);
  return href ? (
    <a href={href} target="_blank" rel="noopener noreferrer" className="font-mono text-foreground-secondary underline decoration-border underline-offset-2 hover:text-accent-secondary">
      {evidenceLabel(e)}
    </a>
  ) : (
    <span className="font-mono text-foreground-secondary">{evidenceLabel(e)}</span>
  );
}

function KindTable({ kind, claims, repo }: { kind: string; claims: DocClaim[]; repo: string }) {
  const s = (v: unknown) => (v == null || v === "" ? "—" : String(v));
  if (kind === "endpoint") {
    return (
      <Table
        head={["Method", "Path", "Handler", "Framework", "Source"]}
        rows={claims.map((c) => [
          <span key="m" className="font-mono text-accent-secondary">{s(c.data.method)}</span>,
          <code key="p" className="font-mono text-foreground">{s(c.data.route)}</code>,
          <code key="h" className="font-mono">{s(c.data.handler)}</code>,
          s(c.data.framework),
          <EvidenceCell key="e" c={c} repo={repo} />,
        ])}
      />
    );
  }
  if (kind === "dependency") {
    return (
      <Table
        head={["Package", "Version", "Type", "Used in", "Purpose", "Source"]}
        rows={claims.map((c) => [
          <code key="n" className="font-mono text-foreground">{s(c.data.name)}</code>,
          <span key="v" className="font-mono">{s(c.data.version)}</span>,
          s(c.data.dependency_type),
          c.data.files ? `${c.data.files} file(s)` : <span key="u" className="text-foreground-secondary">not imported</span>,
          c.data.technology ? `${c.data.technology} (${String(c.data.category).replace("_", "/")})` : "—",
          <EvidenceCell key="e" c={c} repo={repo} />,
        ])}
      />
    );
  }
  if (kind === "env_var") {
    return (
      <Table
        head={["Variable (name only)", "How it is used", "Source"]}
        rows={claims.map((c) => [
          <code key="n" className="font-mono text-foreground">{s(c.data.name)}</code>,
          Array.isArray(c.data.sources) ? (c.data.sources as string[]).join(", ") : "—",
          <EvidenceCell key="e" c={c} repo={repo} />,
        ])}
      />
    );
  }
  // entity
  return (
    <ul className="grid gap-3 md:grid-cols-2">
      {claims.map((c, i) => {
        const fields = (Array.isArray(c.data.fields) ? c.data.fields : []) as { name: string; type: string }[];
        return (
          <li key={i} className="rounded-xl border border-border bg-background/30 p-3">
            <p className="flex flex-wrap items-baseline gap-2">
              <code className="font-mono text-sm text-foreground">{s(c.data.name)}</code>
              {c.data.table && c.data.table !== c.data.name ? <span className="font-mono text-[0.6875rem] text-foreground-secondary">table {s(c.data.table)}</span> : null}
              <span className="font-mono text-[0.625rem] uppercase text-foreground-secondary">{s(c.data.orm)}</span>
            </p>
            {fields.length > 0 && (
              <ul className="mt-2 flex flex-wrap gap-1">
                {fields.slice(0, 16).map((f) => (
                  <li key={f.name} className="rounded border border-border px-1.5 py-px font-mono text-[0.6875rem] text-foreground-secondary">
                    {f.name}
                    <span className="text-foreground-secondary/60">: {f.type}</span>
                  </li>
                ))}
              </ul>
            )}
            <div className="mt-2">
              <EvidenceCell c={c} repo={repo} />
            </div>
          </li>
        );
      })}
    </ul>
  );
}

export function DocumentationSectionView({ section, repo, showOrigin = false }: { section: DocSection; repo: string; showOrigin?: boolean }) {
  const subs = SUBSECTIONS[section.key] ?? [];
  return (
    <div className="space-y-6">
      {subs.map(([key, title]) => {
        const claims = section.claims.filter((c) => c.subsection_key === key);
        if (claims.length === 0) return null;
        const tableKinds = [...new Set(claims.filter((c) => TABLE_KINDS.has(c.kind)).map((c) => c.kind))];
        const statements = claims.filter((c) => !TABLE_KINDS.has(c.kind));
        const limited = (kind: string) => PAGE_LIMIT[kind];
        const shown = statements.filter((c, i, all) => {
          const lim = limited(c.kind);
          return !lim || all.filter((x) => x.kind === c.kind).indexOf(c) < lim;
        });
        const hidden = statements.length - shown.length;
        return (
          <div key={key}>
            <h4 className="font-mono text-eyebrow uppercase text-foreground-secondary">{title}</h4>
            {shown.length > 0 && (
              <ul className="mt-2 space-y-1.5">
                {shown.map((c, i) => (
                  <Statement key={c.id ?? i} c={c} repo={repo} showOrigin={showOrigin} />
                ))}
              </ul>
            )}
            {hidden > 0 && <p className="mt-1 text-xs text-foreground-secondary">+{hidden} more in the full Markdown export.</p>}
            {tableKinds.map((kind) => (
              <div key={kind} className="mt-3">
                <KindTable kind={kind} claims={claims.filter((c) => c.kind === kind)} repo={repo} />
              </div>
            ))}
          </div>
        );
      })}
    </div>
  );
}

export function ClassificationLegend() {
  return (
    <p className="flex flex-wrap items-center gap-2 text-xs text-foreground-secondary">
      {(Object.keys(CLASS_STYLE) as Classification[]).map((k) => (
        <span key={k} className={cn("rounded-full border px-1.5 py-px font-mono text-[0.5625rem] uppercase tracking-[0.1em]", CLASS_STYLE[k].className)}>
          {CLASS_STYLE[k].label}
        </span>
      ))}
      <span>Every statement links to the file and lines it is based on.</span>
    </p>
  );
}
