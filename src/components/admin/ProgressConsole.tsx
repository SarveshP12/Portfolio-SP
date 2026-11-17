"use client";

import { ArrowUpRight, Check, History, Trash2 } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { buttonStyles } from "@/components/ui/Button";
import { projects as portfolioProjects } from "@/data/projects";
import { adminApi, formatDate, type FeatureInput } from "@/lib/admin/api";
import { cn } from "@/lib/utils";
import type { Repository } from "@/types/admin";
import type { ApprovalRecord, Feature, FeaturePriority, Milestone, ProgressStatus } from "@/types/progress";
import { ErrorNote, fieldClass, Panel, Spinner, textareaClass, waitForJob } from "./primitives";

const STATUS: Record<ProgressStatus, { label: string; dot: string; text: string }> = {
  completed: { label: "Completed", dot: "bg-status-active", text: "text-spec-predictive-soft" },
  in_progress: { label: "In progress", dot: "bg-accent-secondary", text: "text-accent-secondary" },
  planned: { label: "Planned", dot: "bg-spec-engineering", text: "text-spec-engineering-soft" },
  blocked: { label: "Blocked", dot: "bg-danger", text: "text-danger" },
  unable_to_verify: { label: "Unable to verify", dot: "bg-status-idle", text: "text-foreground-secondary" },
};
const STATUSES = Object.keys(STATUS) as ProgressStatus[];
const PRIORITIES: FeaturePriority[] = ["critical", "high", "medium", "low"];
const SLUG = /^[a-z0-9][a-z0-9-]{0,99}$/;
const splitList = (s: string) =>
  s
    .split(/[\n,]/)
    .map((x) => x.trim())
    .filter(Boolean);

function Pill({ status, prefix }: { status: ProgressStatus | null; prefix?: string }) {
  if (!status) return <span className="text-xs text-foreground-secondary">{prefix ? `${prefix}: ` : ""}—</span>;
  const m = STATUS[status];
  return (
    <span className={cn("inline-flex items-center gap-1.5 rounded-full border border-border px-2.5 py-1 font-mono text-[0.625rem] uppercase tracking-[0.1em]", m.text)}>
      <span aria-hidden className={cn("size-1.5 rounded-full", m.dot)} />
      {prefix ? `${prefix}: ` : ""}
      {m.label}
    </span>
  );
}

function FeatureForm({
  initial,
  repos,
  milestones,
  onSubmit,
  onCancel,
  submitLabel,
}: {
  initial?: Feature;
  repos: Repository[];
  milestones: Milestone[];
  onSubmit: (body: FeatureInput) => Promise<void>;
  onCancel?: () => void;
  submitLabel: string;
}) {
  const [title, setTitle] = useState(initial?.title ?? "");
  const [description, setDescription] = useState(initial?.description ?? "");
  const [outcome, setOutcome] = useState(initial?.expected_outcome ?? "");
  const [priority, setPriority] = useState<FeaturePriority>(initial?.priority ?? "medium");
  const [repoId, setRepoId] = useState<number | null>(initial?.repository_id ?? repos[0]?.id ?? null);
  const [milestoneId, setMilestoneId] = useState<number | null>(initial?.milestone_id ?? null);
  const [keywords, setKeywords] = useState((initial?.keywords ?? []).join(", "));
  const [paths, setPaths] = useState((initial?.related_paths ?? []).join("\n"));
  const [isPublic, setIsPublic] = useState(initial?.is_public ?? true);
  const [busy, setBusy] = useState(false);

  return (
    <form
      className="grid gap-3 md:grid-cols-2"
      onSubmit={(e) => {
        e.preventDefault();
        setBusy(true);
        void onSubmit({
          title: title.trim(),
          description: description.trim() || null,
          expected_outcome: outcome.trim() || null,
          priority,
          repository_id: repoId,
          milestone_id: milestoneId,
          keywords: splitList(keywords),
          related_paths: splitList(paths),
          is_public: isPublic,
        }).finally(() => setBusy(false));
      }}
    >
      <label className="text-xs text-foreground-secondary md:col-span-2">
        Title
        <input required maxLength={200} value={title} onChange={(e) => setTitle(e.target.value)} className={cn(fieldClass, "mt-1")} />
      </label>
      <label className="text-xs text-foreground-secondary">
        Description <span className="text-foreground-secondary/70">(public once approved)</span>
        <textarea maxLength={4000} value={description} onChange={(e) => setDescription(e.target.value)} className={cn(textareaClass, "mt-1")} />
      </label>
      <label className="text-xs text-foreground-secondary">
        Expected outcome
        <textarea maxLength={2000} value={outcome} onChange={(e) => setOutcome(e.target.value)} className={cn(textareaClass, "mt-1")} />
      </label>
      <label className="text-xs text-foreground-secondary">
        Repository
        <select value={repoId ?? ""} onChange={(e) => setRepoId(e.target.value ? Number(e.target.value) : null)} className={cn(fieldClass, "mt-1")}>
          <option value="">None (cannot be verified from code)</option>
          {repos.map((r) => (
            <option key={r.id} value={r.id}>
              {r.full_name}
            </option>
          ))}
        </select>
      </label>
      <div className="grid grid-cols-2 gap-3">
        <label className="text-xs text-foreground-secondary">
          Priority
          <select value={priority} onChange={(e) => setPriority(e.target.value as FeaturePriority)} className={cn(fieldClass, "mt-1 capitalize")}>
            {PRIORITIES.map((p) => (
              <option key={p} value={p}>
                {p}
              </option>
            ))}
          </select>
        </label>
        <label className="text-xs text-foreground-secondary">
          Milestone
          <select value={milestoneId ?? ""} onChange={(e) => setMilestoneId(e.target.value ? Number(e.target.value) : null)} className={cn(fieldClass, "mt-1")}>
            <option value="">—</option>
            {milestones.map((m) => (
              <option key={m.id} value={m.id}>
                {m.title}
              </option>
            ))}
          </select>
        </label>
      </div>
      <label className="text-xs text-foreground-secondary">
        Keywords <span className="text-foreground-secondary/70">(comma-separated; replace the title when matching code)</span>
        <input value={keywords} onChange={(e) => setKeywords(e.target.value)} placeholder="payments, stripe" className={cn(fieldClass, "mt-1")} />
      </label>
      <label className="text-xs text-foreground-secondary">
        Related paths <span className="text-foreground-secondary/70">(one per line; globs allowed; always count as evidence)</span>
        <textarea value={paths} onChange={(e) => setPaths(e.target.value)} placeholder="backend/app/payments/" className={cn(textareaClass, "mt-1 font-mono text-xs")} />
      </label>
      <label className="inline-flex items-center gap-2 text-sm text-foreground-secondary md:col-span-2">
        <input type="checkbox" checked={isPublic} onChange={(e) => setIsPublic(e.target.checked)} className="accent-[var(--accent)]" />
        Show on the public project page once approved
      </label>
      <div className="flex gap-2 md:col-span-2">
        <button type="submit" disabled={busy || !title.trim()} className={buttonStyles({ variant: "primary", size: "sm", disabled: busy || !title.trim() })}>
          {submitLabel}
        </button>
        {onCancel && (
          <button type="button" onClick={onCancel} className={buttonStyles({ variant: "ghost", size: "sm" })}>
            Cancel
          </button>
        )}
      </div>
    </form>
  );
}

function FeatureCard({
  feature,
  repos,
  milestones,
  onChanged,
  onDeleted,
}: {
  feature: Feature;
  repos: Repository[];
  milestones: Milestone[];
  onChanged: (f: Feature) => void;
  onDeleted: () => void;
}) {
  const [mode, setMode] = useState<"view" | "edit" | "override" | "note" | "evidence">("view");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [status, setStatus] = useState<ProgressStatus>(feature.suggested_status ?? "planned");
  const [note, setNote] = useState("");
  const [reason, setReason] = useState("");
  const [completedOn, setCompletedOn] = useState(feature.completed_on ?? "");
  const [evKind, setEvKind] = useState("manual");
  const [evRef, setEvRef] = useState("");
  const [evUrl, setEvUrl] = useState("");
  const [history, setHistory] = useState<ApprovalRecord[] | null>(null);
  const a = feature.assessment;
  const repo = repos.find((r) => r.id === feature.repository_id);

  async function act(fn: () => Promise<{ feature: Feature }>) {
    setBusy(true);
    setError(null);
    try {
      const { feature: f } = await fn();
      onChanged(f);
      setMode("view");
      setNote("");
      setHistory(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Action failed.");
    } finally {
      setBusy(false);
    }
  }

  if (mode === "edit") {
    return (
      <li className="p-4">
        <FeatureForm
          initial={feature}
          repos={repos}
          milestones={milestones}
          submitLabel="Save"
          onCancel={() => setMode("view")}
          onSubmit={(body) => act(() => adminApi.updateFeature(feature.id, body))}
        />
        {error && <ErrorNote className="mt-3">{error}</ErrorNote>}
      </li>
    );
  }

  return (
    <li className="space-y-3 p-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="text-sm font-medium text-foreground">
            {feature.title}
            {!feature.is_public && <span className="ml-2 font-mono text-[0.625rem] uppercase text-foreground-secondary">private</span>}
          </p>
          <p className="mt-0.5 text-xs text-foreground-secondary">
            <span className="capitalize">{feature.priority}</span> priority · {repo?.full_name ?? "no repository"}
            {feature.keywords.length > 0 && ` · keywords: ${feature.keywords.join(", ")}`}
          </p>
          {feature.description && <p className="mt-1 text-xs leading-relaxed text-foreground-secondary">{feature.description}</p>}
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Pill status={feature.suggested_status} prefix={`Suggested${a ? ` (${a.confidence})` : ""}`} />
          <Pill status={feature.approved_status} prefix="Approved" />
        </div>
      </div>

      {a && (
        <details className="rounded-xl border border-border bg-background/40 px-3 py-2 text-xs" open={feature.needs_review}>
          <summary className="cursor-pointer text-foreground-secondary">
            Why {STATUS[a.suggested_status].label.toLowerCase()}? · {a.trigger} · {formatDate(a.created_at)}
            {a.commit_sha && ` · ${a.commit_sha.slice(0, 7)}`}
          </summary>
          <ul className="mt-2 list-disc space-y-1 pl-4 text-foreground-secondary">
            {a.rationale.map((r, i) => (
              <li key={i}>
                {r.text}
                {r.evidence && r.evidence.length > 0 && <span className="block font-mono text-[0.6875rem] text-foreground-secondary/80">{r.evidence.slice(0, 4).join(" · ")}</span>}
              </li>
            ))}
          </ul>
          {a.affected_by.length > 0 && (
            <p className="mt-2 text-foreground">
              Affected by recent change: <span className="font-mono">{a.affected_by.slice(0, 6).join(", ")}</span>
            </p>
          )}
          <p className="mt-2 font-mono text-[0.6875rem] text-foreground-secondary/80">
            {Object.entries(a.signals)
              .filter(([, v]) => v !== null && v !== 0)
              .map(([k, v]) => `${k}=${String(v)}`)
              .join(" · ")}
          </p>
        </details>
      )}

      {feature.evidence && feature.evidence.length > 0 && (
        <details className="text-xs">
          <summary className="cursor-pointer text-foreground-secondary">Evidence ({feature.evidence.length})</summary>
          <ul className="mt-2 space-y-1">
            {feature.evidence.map((e) => (
              <li key={e.id} className="flex items-center gap-2">
                <span className="w-20 shrink-0 font-mono text-[0.6875rem] uppercase text-foreground-secondary">{e.kind}</span>
                <span className={cn("min-w-0 truncate", e.strength === "weak" ? "text-foreground-secondary" : "text-foreground")}>
                  {e.url ? (
                    <a href={e.url} target="_blank" rel="noopener noreferrer" className="hover:underline">
                      {e.title ?? e.reference} <ArrowUpRight aria-hidden className="inline size-3 text-accent-secondary" />
                    </a>
                  ) : (
                    (e.title ?? e.reference)
                  )}
                </span>
                <span className="shrink-0 text-foreground-secondary">{e.origin === "admin" ? `added by @${e.created_by}` : e.strength}</span>
                {e.origin === "admin" && (
                  <button
                    type="button"
                    aria-label="Remove evidence"
                    onClick={() =>
                      void adminApi.removeFeatureEvidence(feature.id, e.id).then(
                        () => onChanged({ ...feature, evidence: feature.evidence?.filter((x) => x.id !== e.id) }),
                        (err: Error) => setError(err.message),
                      )
                    }
                    className="text-foreground-secondary hover:text-danger"
                  >
                    <Trash2 className="size-3.5" />
                  </button>
                )}
              </li>
            ))}
          </ul>
        </details>
      )}

      {feature.manual_notes && (
        <pre className="whitespace-pre-wrap rounded-xl border border-dashed border-border px-3 py-2 font-sans text-xs text-foreground-secondary">
          <span className="font-mono text-[0.625rem] uppercase">Internal notes (never public)</span>
          {"\n"}
          {feature.manual_notes}
        </pre>
      )}
      {feature.blocked_reason && <p className="text-xs text-danger">Blocked: {feature.blocked_reason} (internal)</p>}
      {feature.completed_on && <p className="text-xs text-foreground-secondary">Completed on {feature.completed_on}</p>}

      <div className="flex flex-wrap gap-2">
        {feature.needs_review && feature.suggested_status && (
          <button
            type="button"
            disabled={busy}
            onClick={() => void act(() => adminApi.acceptSuggestion(feature.id))}
            className={buttonStyles({ variant: "primary", size: "sm", disabled: busy })}
          >
            <Check aria-hidden className="size-3.5" /> Accept “{STATUS[feature.suggested_status].label}”
          </button>
        )}
        {(["override", "note", "evidence"] as const).map((m) => (
          <button key={m} type="button" onClick={() => setMode(mode === m ? "view" : m)} className={buttonStyles({ variant: "secondary", size: "sm" })}>
            {m === "override" ? "Set status" : m === "note" ? "Add note" : "Add evidence"}
          </button>
        ))}
        <button type="button" onClick={() => setMode("edit")} className={buttonStyles({ variant: "ghost", size: "sm" })}>
          Edit
        </button>
        <button
          type="button"
          onClick={() =>
            history ? setHistory(null) : void adminApi.featureHistory(feature.id).then((h) => setHistory(h.approvals), (err: Error) => setError(err.message))
          }
          className={buttonStyles({ variant: "ghost", size: "sm" })}
        >
          <History aria-hidden className="size-3.5" /> History
        </button>
        <button
          type="button"
          onClick={() => {
            if (!window.confirm(`Delete “${feature.title}” and its assessment history?`)) return;
            void adminApi.deleteFeature(feature.id).then(onDeleted, (err: Error) => setError(err.message));
          }}
          className={buttonStyles({ variant: "ghost", size: "sm", className: "hover:text-danger" })}
        >
          Delete
        </button>
      </div>

      {mode === "override" && (
        <form
          className="grid gap-2 rounded-xl border border-border p-3 sm:grid-cols-2"
          onSubmit={(e) => {
            e.preventDefault();
            void act(() =>
              adminApi.setFeatureStatus(feature.id, {
                status,
                note: note || null,
                completed_on: status === "completed" && completedOn ? completedOn : null,
                blocked_reason: status === "blocked" ? reason : null,
              }),
            );
          }}
        >
          <label className="text-xs text-foreground-secondary">
            Approved status
            <select value={status} onChange={(e) => setStatus(e.target.value as ProgressStatus)} className={cn(fieldClass, "mt-1")}>
              {STATUSES.map((s) => (
                <option key={s} value={s}>
                  {STATUS[s].label}
                </option>
              ))}
            </select>
          </label>
          {status === "completed" && (
            <label className="text-xs text-foreground-secondary">
              Completion date
              <input type="date" value={completedOn} onChange={(e) => setCompletedOn(e.target.value)} className={cn(fieldClass, "mt-1")} />
            </label>
          )}
          {status === "blocked" && (
            <label className="text-xs text-foreground-secondary">
              Reason (required, internal)
              <input required value={reason} onChange={(e) => setReason(e.target.value)} className={cn(fieldClass, "mt-1")} />
            </label>
          )}
          <label className="text-xs text-foreground-secondary sm:col-span-2">
            Note (internal)
            <input value={note} onChange={(e) => setNote(e.target.value)} className={cn(fieldClass, "mt-1")} />
          </label>
          <div className="sm:col-span-2">
            <button type="submit" disabled={busy} className={buttonStyles({ variant: "primary", size: "sm", disabled: busy })}>
              Approve status
            </button>
          </div>
        </form>
      )}

      {mode === "note" && (
        <form
          className="flex flex-wrap gap-2"
          onSubmit={(e) => {
            e.preventDefault();
            if (note.trim()) void act(() => adminApi.addFeatureNote(feature.id, note.trim()));
          }}
        >
          <input value={note} onChange={(e) => setNote(e.target.value)} placeholder="Internal note (never public)" className={cn(fieldClass, "min-w-0 flex-1")} />
          <button type="submit" disabled={busy || !note.trim()} className={buttonStyles({ variant: "primary", size: "sm", disabled: busy || !note.trim() })}>
            Save note
          </button>
        </form>
      )}

      {mode === "evidence" && (
        <form
          className="grid gap-2 sm:grid-cols-[8rem_minmax(0,1fr)_minmax(0,1fr)_auto]"
          onSubmit={(e) => {
            e.preventDefault();
            void act(() => adminApi.addFeatureEvidence(feature.id, { kind: evKind, reference: evRef.trim(), url: evUrl.trim() || null }));
          }}
        >
          <select aria-label="Kind" value={evKind} onChange={(e) => setEvKind(e.target.value)} className={fieldClass}>
            {["manual", "file", "commit", "pull_request", "test", "release", "issue"].map((k) => (
              <option key={k} value={k}>
                {k}
              </option>
            ))}
          </select>
          <input required aria-label="Reference" value={evRef} onChange={(e) => setEvRef(e.target.value)} placeholder="Reference" className={fieldClass} />
          <input aria-label="URL" type="url" value={evUrl} onChange={(e) => setEvUrl(e.target.value)} placeholder="https://… (optional)" className={fieldClass} />
          <button type="submit" disabled={busy || !evRef.trim()} className={buttonStyles({ variant: "primary", size: "sm", disabled: busy || !evRef.trim() })}>
            Add
          </button>
        </form>
      )}

      {feature.approved_status === "completed" && mode === "view" && (
        <label className="flex items-center gap-2 text-xs text-foreground-secondary">
          Completion date
          <input
            type="date"
            value={feature.completed_on ?? ""}
            onChange={(e) => void act(() => adminApi.setCompletionDate(feature.id, e.target.value || null))}
            className={cn(fieldClass, "h-8 w-auto")}
          />
        </label>
      )}

      {history && (
        <ol className="space-y-1 rounded-xl border border-border bg-background/40 p-3 text-xs text-foreground-secondary">
          {history.length === 0 && <li>No human actions yet.</li>}
          {history.map((h, i) => (
            <li key={i}>
              <span className="font-mono">{formatDate(h.created_at)}</span> · @{h.actor} · {h.action}
              {h.new_status && ` → ${h.new_status}`}
              {h.note && ` — ${h.note}`}
            </li>
          ))}
        </ol>
      )}
      {error && <ErrorNote>{error}</ErrorNote>}
    </li>
  );
}

function MilestoneRow({ milestone, onChanged, onDeleted }: { milestone: Milestone; onChanged: (m: Milestone) => void; onDeleted: () => void }) {
  const [error, setError] = useState<string | null>(null);
  const update = (patch: Partial<Milestone>) => {
    const next = { ...milestone, ...patch };
    void adminApi
      .updateMilestone(milestone.id, {
        title: next.title,
        description: next.description,
        target_date: next.target_date,
        status: next.status,
        completed_on: next.completed_on,
        is_public: next.is_public,
      })
      .then((r) => onChanged(r.milestone), (err: Error) => setError(err.message));
  };
  return (
    <li className="flex flex-wrap items-center gap-3 px-4 py-3 text-sm">
      <span className="min-w-0 flex-1 truncate text-foreground">{milestone.title}</span>
      <select aria-label="Milestone status" value={milestone.status} onChange={(e) => update({ status: e.target.value as Milestone["status"] })} className={cn(fieldClass, "h-8 w-auto")}>
        {(["planned", "in_progress", "completed", "blocked"] as const).map((s) => (
          <option key={s} value={s}>
            {s.replace("_", " ")}
          </option>
        ))}
      </select>
      <input
        type="date"
        aria-label={milestone.status === "completed" ? "Completed on" : "Target date"}
        value={(milestone.status === "completed" ? milestone.completed_on : milestone.target_date) ?? ""}
        onChange={(e) => update(milestone.status === "completed" ? { completed_on: e.target.value || null } : { target_date: e.target.value || null })}
        className={cn(fieldClass, "h-8 w-auto")}
      />
      <label className="inline-flex items-center gap-1.5 text-xs text-foreground-secondary">
        <input type="checkbox" checked={milestone.is_public} onChange={(e) => update({ is_public: e.target.checked })} className="accent-[var(--accent)]" />
        public
      </label>
      <button
        type="button"
        aria-label="Delete milestone"
        onClick={() => window.confirm(`Delete milestone “${milestone.title}”?`) && void adminApi.deleteMilestone(milestone.id).then(onDeleted, (err: Error) => setError(err.message))}
        className="text-foreground-secondary hover:text-danger"
      >
        <Trash2 className="size-4" />
      </button>
      {error && <span className="w-full text-xs text-danger">{error}</span>}
    </li>
  );
}

/**
 * Private progress console: define features per project, run the evidence-based
 * assessment, and approve, override or annotate the suggestions. Only approved,
 * public features ever reach the public project page.
 */
export function ProgressConsole() {
  const [repos, setRepos] = useState<Repository[]>([]);
  const [known, setKnown] = useState<{ slug: string; features: number; needs_review: number }[]>([]);
  const [queue, setQueue] = useState<Feature[]>([]);
  const [slug, setSlug] = useState<string>(portfolioProjects[0]?.slug ?? "");
  const [customSlug, setCustomSlug] = useState("");
  const [features, setFeatures] = useState<Feature[] | null>(null);
  const [milestones, setMilestones] = useState<Milestone[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [adding, setAdding] = useState(false);
  const [assessing, setAssessing] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [milestoneTitle, setMilestoneTitle] = useState("");

  const loadOverview = useCallback(async () => {
    try {
      const [p, q] = await Promise.all([adminApi.progressProjects(), adminApi.reviewQueue()]);
      setKnown(p.projects);
      setQueue(q.features);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load progress.");
    }
  }, []);

  const loadProject = useCallback(async (s: string) => {
    if (!SLUG.test(s)) return;
    setFeatures(null);
    try {
      const data = await adminApi.projectProgress(s);
      setFeatures(data.features);
      setMilestones(data.milestones);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load project.");
    }
  }, []);

  useEffect(() => {
    adminApi.repositories().then((r) => setRepos(r.repositories), () => undefined);
    // eslint-disable-next-line react-hooks/set-state-in-effect -- initial fetch on mount
    void loadOverview();
  }, [loadOverview]);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- refetch on project change
    void loadProject(slug);
  }, [slug, loadProject]);

  const slugs = Array.from(new Set([...portfolioProjects.map((p) => p.slug), ...known.map((k) => k.slug)]));
  const titleFor = (s: string) => portfolioProjects.find((p) => p.slug === s)?.title ?? s;

  async function assess() {
    setAssessing(true);
    setMessage(null);
    setError(null);
    try {
      const { job_id } = await adminApi.assessProject(slug);
      const job = await waitForJob(adminApi.job, job_id, 600_000);
      setMessage(job.status === "completed" ? "Assessment finished — review the suggestions below." : `Assessment ${job.status}${job.error ? `: ${job.error}` : ""}`);
      await Promise.all([loadProject(slug), loadOverview()]);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Assessment failed.");
    } finally {
      setAssessing(false);
    }
  }

  const replace = (f: Feature) => {
    setFeatures((prev) => prev?.map((x) => (x.id === f.id ? { ...x, ...f } : x)) ?? null);
    void loadOverview();
  };

  return (
    <div className="space-y-8">
      {error && <ErrorNote>{error}</ErrorNote>}

      <Panel eyebrow="Needs review" title={`Review queue (${queue.length})`}>
        {queue.length === 0 ? (
          <p className="text-sm text-foreground-secondary">Every suggestion has been reviewed.</p>
        ) : (
          <ul className="divide-y divide-border rounded-xl border border-border">
            {queue.map((f) => (
              <li key={f.id} className="flex flex-wrap items-center justify-between gap-3 px-4 py-2.5 text-sm">
                <button type="button" onClick={() => setSlug(f.project_slug)} className="min-w-0 truncate text-left text-foreground hover:underline">
                  {titleFor(f.project_slug)} · {f.title}
                </button>
                <span className="flex flex-wrap items-center gap-2">
                  <Pill status={f.approved_status} prefix="Approved" />
                  <span aria-hidden className="text-foreground-secondary">→</span>
                  <Pill status={f.suggested_status} prefix="Suggested" />
                </span>
              </li>
            ))}
          </ul>
        )}
      </Panel>

      <Panel
        eyebrow="Project"
        title={titleFor(slug)}
        actions={
          <>
            <button
              type="button"
              disabled={assessing || !features?.length}
              onClick={() => void assess()}
              className={buttonStyles({ variant: "primary", size: "sm", disabled: assessing || !features?.length })}
            >
              {assessing ? "Assessing…" : "Run assessment"}
            </button>
            <a href={`/projects/${slug}#progress`} target="_blank" rel="noopener noreferrer" className={buttonStyles({ variant: "ghost", size: "sm" })}>
              Public page <ArrowUpRight aria-hidden className="size-3.5" />
            </a>
          </>
        }
      >
        <div className="flex flex-wrap items-end gap-3">
          <label className="text-xs text-foreground-secondary">
            Project
            <select value={slug} onChange={(e) => setSlug(e.target.value)} className={cn(fieldClass, "mt-1 w-auto min-w-[16rem]")}>
              {slugs.map((s) => {
                const k = known.find((x) => x.slug === s);
                return (
                  <option key={s} value={s}>
                    {titleFor(s)}
                    {k ? ` (${k.features}${k.needs_review ? `, ${k.needs_review} to review` : ""})` : ""}
                  </option>
                );
              })}
            </select>
          </label>
          <form
            className="flex items-end gap-2"
            onSubmit={(e) => {
              e.preventDefault();
              if (SLUG.test(customSlug)) {
                setSlug(customSlug);
                setCustomSlug("");
              }
            }}
          >
            <label className="text-xs text-foreground-secondary">
              Other slug
              <input value={customSlug} onChange={(e) => setCustomSlug(e.target.value.toLowerCase())} placeholder="github-12" pattern="[a-z0-9][a-z0-9\-]{0,99}" className={cn(fieldClass, "mt-1 w-44")} />
            </label>
            <button type="submit" className={buttonStyles({ variant: "secondary", size: "sm" })}>
              Open
            </button>
          </form>
        </div>
        {message && <p className="mt-4 text-sm text-foreground">{message}</p>}
        <p className="mt-4 text-xs leading-relaxed text-foreground-secondary">
          Suggestions come from rules over the repository analysis: implementation (symbols, endpoints, models), tests that match or import it, CI on
          the default branch, and activity. Commit counts never decide completion. Suggestions are never published until approved here.
        </p>
      </Panel>

      {features === null ? (
        <Spinner label="Loading features" />
      ) : (
        <Panel
          eyebrow="Features"
          title={`${features.length} feature${features.length === 1 ? "" : "s"}`}
          actions={
            !adding && (
              <button type="button" onClick={() => setAdding(true)} className={buttonStyles({ variant: "secondary", size: "sm" })}>
                Add feature
              </button>
            )
          }
        >
          {adding && (
            <div className="mb-5 rounded-xl border border-border p-4">
              <FeatureForm
                repos={repos}
                milestones={milestones}
                submitLabel="Create feature"
                onCancel={() => setAdding(false)}
                onSubmit={async (body) => {
                  try {
                    const { feature } = await adminApi.createFeature(slug, body);
                    setFeatures((prev) => [...(prev ?? []), feature]);
                    setAdding(false);
                    void loadOverview();
                  } catch (err) {
                    setError(err instanceof Error ? err.message : "Could not create feature.");
                  }
                }}
              />
            </div>
          )}
          {features.length === 0 ? (
            <p className="text-sm text-foreground-secondary">No features defined for this project yet.</p>
          ) : (
            <ul className="divide-y divide-border rounded-xl border border-border">
              {features.map((f) => (
                <FeatureCard
                  key={f.id}
                  feature={f}
                  repos={repos}
                  milestones={milestones}
                  onChanged={replace}
                  onDeleted={() => {
                    setFeatures((prev) => prev?.filter((x) => x.id !== f.id) ?? null);
                    void loadOverview();
                  }}
                />
              ))}
            </ul>
          )}
        </Panel>
      )}

      <Panel eyebrow="Roadmap" title="Milestones">
        <form
          className="mb-4 flex flex-wrap gap-2"
          onSubmit={(e) => {
            e.preventDefault();
            if (!milestoneTitle.trim()) return;
            void adminApi.createMilestone(slug, { title: milestoneTitle.trim() }).then(
              (r) => {
                setMilestones((prev) => [...prev, r.milestone]);
                setMilestoneTitle("");
              },
              (err: Error) => setError(err.message),
            );
          }}
        >
          <input value={milestoneTitle} onChange={(e) => setMilestoneTitle(e.target.value)} placeholder="New milestone title" maxLength={200} className={cn(fieldClass, "min-w-0 flex-1")} />
          <button type="submit" disabled={!milestoneTitle.trim()} className={buttonStyles({ variant: "secondary", size: "sm", disabled: !milestoneTitle.trim() })}>
            Add milestone
          </button>
        </form>
        {milestones.length === 0 ? (
          <p className="text-sm text-foreground-secondary">No milestones.</p>
        ) : (
          <ul className="divide-y divide-border rounded-xl border border-border">
            {milestones.map((m) => (
              <MilestoneRow
                key={m.id}
                milestone={m}
                onChanged={(n) => setMilestones((prev) => prev.map((x) => (x.id === n.id ? n : x)))}
                onDeleted={() => setMilestones((prev) => prev.filter((x) => x.id !== m.id))}
              />
            ))}
          </ul>
        )}
      </Panel>
    </div>
  );
}
