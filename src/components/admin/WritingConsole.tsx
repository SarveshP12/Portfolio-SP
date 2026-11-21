"use client";

import { ExternalLink } from "lucide-react";
import { useCallback, useEffect, useId, useState } from "react";
import { buttonStyles } from "@/components/ui/Button";
import { categoryMeta, platformMeta } from "@/data/articles";
import { adminApi } from "@/lib/admin/api";
import { cn } from "@/lib/utils";
import type { WritingEntry, WritingEntryInput } from "@/types/admin";
import { ErrorNote, fieldClass, Panel, Spinner, textareaClass } from "./primitives";

type Platform = WritingEntry["platform"];
type Category = WritingEntry["category"];

const CATEGORIES = Object.keys(categoryMeta) as Category[];
const PLATFORMS: Platform[] = ["linkedin", "medium"];
const LIVE_NOTE = "It will be on the site within about a minute.";

/** "2026-11-18" → "18 Nov 2026", without a timezone shift (date-only values). */
function postDate(iso: string) {
  const [y, m, d] = iso.split("-").map(Number);
  return new Date(y, m - 1, d).toLocaleDateString("en-GB", { day: "2-digit", month: "short", year: "numeric" });
}

const today = () => new Date().toLocaleDateString("en-CA"); // YYYY-MM-DD in local time

/** Guess the platform from a pasted link so the select follows the paste. */
function platformOf(url: string): Platform | null {
  try {
    const host = new URL(url.trim()).hostname.toLowerCase();
    if (host === "linkedin.com" || host.endsWith(".linkedin.com")) return "linkedin";
    if (host === "medium.com" || host.endsWith(".medium.com")) return "medium";
  } catch {
    /* not a URL yet */
  }
  return null;
}

const splitTags = (s: string) =>
  s
    .split(/[,\n]/)
    .map((t) => t.trim())
    .filter(Boolean);

function EntryForm({
  initial,
  submitLabel,
  onSubmit,
  onCancel,
}: {
  initial?: WritingEntry;
  submitLabel: string;
  onSubmit: (body: WritingEntryInput) => Promise<boolean>;
  onCancel?: () => void;
}) {
  const id = useId();
  const [platform, setPlatform] = useState<Platform>(initial?.platform ?? "linkedin");
  const [url, setUrl] = useState(initial?.url ?? "");
  const [title, setTitle] = useState(initial?.title ?? "");
  const [excerpt, setExcerpt] = useState(initial?.excerpt ?? "");
  const [publishedOn, setPublishedOn] = useState(initial?.published_on ?? today());
  const [category, setCategory] = useState<Category>(initial?.category ?? "ai");
  const [tags, setTags] = useState((initial?.tags ?? []).join(", "));
  const [cover, setCover] = useState(initial?.cover_image_url ?? "");
  const [minutes, setMinutes] = useState(initial?.reading_minutes ? String(initial.reading_minutes) : "");
  const [featured, setFeatured] = useState(initial?.featured ?? false);
  const [visible, setVisible] = useState(initial?.is_visible ?? true);
  const [busy, setBusy] = useState(false);

  const ready = url.trim() && title.trim() && publishedOn;

  return (
    <form
      aria-label={initial ? `Edit “${initial.title}”` : "Add a post"}
      className="grid gap-3 md:grid-cols-2"
      onSubmit={(e) => {
        e.preventDefault();
        setBusy(true);
        void onSubmit({
          platform,
          url: url.trim(),
          title: title.trim(),
          excerpt: excerpt.trim(),
          category,
          tags: splitTags(tags),
          published_on: publishedOn,
          cover_image_url: cover.trim() || null,
          reading_minutes: minutes ? Number(minutes) : null,
          featured,
          is_visible: visible,
        })
          .then((ok) => {
            if (ok && !initial) {
              setUrl("");
              setTitle("");
              setExcerpt("");
              setTags("");
              setCover("");
              setMinutes("");
              setFeatured(false);
              setVisible(true);
              setPublishedOn(today());
            }
          })
          .finally(() => setBusy(false));
      }}
    >
      <label className="text-xs text-foreground-secondary md:col-span-2">
        Post link <span className="text-foreground-secondary/70">(on the post: “…” → Copy link to post)</span>
        <input
          required
          type="url"
          inputMode="url"
          maxLength={2000}
          value={url}
          onChange={(e) => {
            setUrl(e.target.value);
            const guess = platformOf(e.target.value);
            if (guess) setPlatform(guess);
          }}
          placeholder="https://www.linkedin.com/posts/…"
          className={cn(fieldClass, "mt-1")}
        />
      </label>
      <label className="text-xs text-foreground-secondary">
        Platform
        <select value={platform} onChange={(e) => setPlatform(e.target.value as Platform)} className={cn(fieldClass, "mt-1")}>
          {PLATFORMS.map((p) => (
            <option key={p} value={p}>
              {platformMeta[p].label}
            </option>
          ))}
        </select>
      </label>
      <label className="text-xs text-foreground-secondary">
        Posted on
        <input
          required
          type="date"
          max={today()}
          value={publishedOn}
          onChange={(e) => setPublishedOn(e.target.value)}
          className={cn(fieldClass, "mt-1")}
        />
      </label>
      <label className="text-xs text-foreground-secondary md:col-span-2">
        Title <span className="text-foreground-secondary/70">(LinkedIn posts have none: use the first line or a short summary)</span>
        <input required maxLength={200} value={title} onChange={(e) => setTitle(e.target.value)} className={cn(fieldClass, "mt-1")} />
      </label>
      <label className="text-xs text-foreground-secondary md:col-span-2">
        Opening lines <span className="text-foreground-secondary/70">(shown on the card, up to 600 characters)</span>
        <textarea maxLength={600} value={excerpt} onChange={(e) => setExcerpt(e.target.value)} className={cn(textareaClass, "mt-1")} />
        <span className="mt-1 block text-right font-mono text-[0.6875rem]" aria-live="polite">
          {excerpt.length}/600
        </span>
      </label>
      <label className="text-xs text-foreground-secondary">
        Topic
        <select value={category} onChange={(e) => setCategory(e.target.value as Category)} className={cn(fieldClass, "mt-1")}>
          {CATEGORIES.map((c) => (
            <option key={c} value={c}>
              {categoryMeta[c].label}
            </option>
          ))}
        </select>
      </label>
      <label className="text-xs text-foreground-secondary">
        Tags <span className="text-foreground-secondary/70">(comma-separated, up to 8)</span>
        <input value={tags} onChange={(e) => setTags(e.target.value)} placeholder="rag, agents" className={cn(fieldClass, "mt-1")} />
      </label>
      <label className="text-xs text-foreground-secondary">
        Cover image link <span className="text-foreground-secondary/70">(optional, https)</span>
        <input
          type="url"
          inputMode="url"
          maxLength={1000}
          value={cover}
          onChange={(e) => setCover(e.target.value)}
          aria-describedby={`${id}-cover`}
          className={cn(fieldClass, "mt-1")}
        />
        <span id={`${id}-cover`} className="mt-1 block text-foreground-secondary/70">
          LinkedIn image links expire after a while; leave empty for a generated cover.
        </span>
      </label>
      <label className="text-xs text-foreground-secondary">
        Reading time, minutes <span className="text-foreground-secondary/70">(optional)</span>
        <input
          type="number"
          min={1}
          max={120}
          value={minutes}
          onChange={(e) => setMinutes(e.target.value)}
          className={cn(fieldClass, "mt-1")}
        />
      </label>
      <div className="flex flex-wrap gap-x-6 gap-y-2 md:col-span-2">
        <label className="inline-flex items-center gap-2 text-sm text-foreground-secondary">
          <input type="checkbox" checked={visible} onChange={(e) => setVisible(e.target.checked)} className="accent-accent" />
          Show on the site
        </label>
        <label className="inline-flex items-center gap-2 text-sm text-foreground-secondary">
          <input type="checkbox" checked={featured} onChange={(e) => setFeatured(e.target.checked)} className="accent-accent" />
          Feature it (lead card)
        </label>
      </div>
      <div className="flex gap-2 md:col-span-2">
        <button type="submit" disabled={busy || !ready} className={buttonStyles({ variant: "primary", size: "sm", disabled: busy || !ready })}>
          {busy ? "Saving…" : submitLabel}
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

function EntryRow({
  entry,
  canEdit,
  onSave,
  onDelete,
}: {
  entry: WritingEntry;
  canEdit: boolean;
  onSave: (id: number, body: Partial<WritingEntryInput>) => Promise<boolean>;
  onDelete: (entry: WritingEntry) => Promise<void>;
}) {
  const [editing, setEditing] = useState(false);
  const [busy, setBusy] = useState(false);

  if (editing) {
    return (
      <li className="rounded-xl border border-accent/40 bg-background/40 p-4">
        <EntryForm
          initial={entry}
          submitLabel="Save changes"
          onCancel={() => setEditing(false)}
          onSubmit={async (body) => {
            const ok = await onSave(entry.id, body);
            if (ok) setEditing(false);
            return ok;
          }}
        />
      </li>
    );
  }

  return (
    <li className={cn("rounded-xl border border-border bg-background/40 p-4", !entry.is_visible && "opacity-70")}>
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1 font-mono text-[0.6875rem] uppercase tracking-[0.12em] text-foreground-secondary">
        <span>{platformMeta[entry.platform].label}</span>
        <span aria-hidden>/</span>
        <span>{postDate(entry.published_on)}</span>
        <span aria-hidden>/</span>
        <span>{categoryMeta[entry.category].label}</span>
        {entry.featured && <span className="text-accent-secondary">Featured</span>}
        {!entry.is_visible && <span className="text-status-pending">Hidden</span>}
      </div>
      <p className="mt-1.5 wrap-break-word text-sm font-medium text-foreground">{entry.title}</p>
      {entry.excerpt && <p className="mt-1 line-clamp-2 wrap-break-word text-sm text-foreground-secondary">{entry.excerpt}</p>}
      <div className="mt-3 flex flex-wrap items-center gap-2">
        <a
          href={entry.url}
          target="_blank"
          rel="noopener noreferrer"
          className="inline-flex items-center gap-1 text-sm text-accent-secondary hover:underline"
        >
          Open post <ExternalLink aria-hidden className="size-3.5" />
          <span className="sr-only">(opens in a new tab)</span>
        </a>
        {canEdit && (
          <>
            <button type="button" onClick={() => setEditing(true)} className={buttonStyles({ variant: "secondary", size: "sm" })}>
              Edit<span className="sr-only"> “{entry.title}”</span>
            </button>
            <button
              type="button"
              disabled={busy}
              onClick={() => {
                setBusy(true);
                void onSave(entry.id, { is_visible: !entry.is_visible }).finally(() => setBusy(false));
              }}
              className={buttonStyles({ variant: "secondary", size: "sm", disabled: busy })}
            >
              {entry.is_visible ? "Hide" : "Show"}
              <span className="sr-only"> “{entry.title}”</span>
            </button>
            <button
              type="button"
              disabled={busy}
              onClick={() => {
                setBusy(true);
                void onDelete(entry).finally(() => setBusy(false));
              }}
              className={buttonStyles({ variant: "ghost", size: "sm", className: "text-danger hover:text-danger" })}
            >
              Delete<span className="sr-only"> “{entry.title}”</span>
            </button>
          </>
        )}
      </div>
    </li>
  );
}

export function WritingConsole() {
  const [entries, setEntries] = useState<WritingEntry[] | null>(null);
  const [canEdit, setCanEdit] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const load = useCallback(
    () =>
      Promise.all([adminApi.me(), adminApi.writingEntries()]).then(
        ([me, list]) => {
          setCanEdit(me.role === "admin");
          setEntries(list.entries);
        },
        (err) => setError(err instanceof Error ? err.message : "Could not load writing."),
      ),
    [],
  );

  useEffect(() => {
    void load();
  }, [load]);

  const run = async (action: () => Promise<unknown>, done: string): Promise<boolean> => {
    setError(null);
    setNotice(null);
    try {
      await action();
      setNotice(done);
      await load();
      return true;
    } catch (err) {
      setError(err instanceof Error ? err.message : "Request failed.");
      return false;
    }
  };

  const visible = entries?.filter((e) => e.is_visible).length ?? 0;

  return (
    <div className="grid gap-6">
      <div aria-live="polite" className="empty:hidden">
        {notice && (
          <p role="status" className="rounded-xl border border-status-active/40 bg-status-active/5 px-4 py-3 text-sm text-foreground">
            {notice}
          </p>
        )}
      </div>
      {error && <ErrorNote title="Not saved">{error}</ErrorNote>}

      {canEdit && (
        <Panel eyebrow="LinkedIn · Medium" title="Add a post">
          <EntryForm
            submitLabel="Add post"
            onSubmit={(body) => run(() => adminApi.createWritingEntry(body), `Added “${body.title}”. ${body.is_visible ? LIVE_NOTE : "It is hidden."}`)}
          />
        </Panel>
      )}

      <Panel
        eyebrow={entries ? `${visible} shown · ${entries.length - visible} hidden` : undefined}
        title="Your posts"
      >
        {!canEdit && entries && <p className="mb-4 text-sm text-foreground-secondary">Read-only: only admins can add or change posts.</p>}
        {entries === null ? (
          error ? null : <Spinner label="Loading posts" />
        ) : entries.length === 0 ? (
          <p className="text-sm text-foreground-secondary">
            No posts yet. Medium stories still appear on their own from the RSS feed; add LinkedIn posts here.
          </p>
        ) : (
          <ul aria-label="Writing entries" className="grid gap-3">
            {entries.map((entry) => (
              <EntryRow
                key={entry.id}
                entry={entry}
                canEdit={canEdit}
                onSave={(id, body) =>
                  run(
                    () => adminApi.updateWritingEntry(id, body),
                    body.is_visible === false && Object.keys(body).length === 1
                      ? `Hidden “${entry.title}”. It will be off the site within about a minute.`
                      : `Saved “${body.title ?? entry.title}”. ${LIVE_NOTE}`,
                  )
                }
                onDelete={async (e) => {
                  if (!window.confirm(`Delete “${e.title}”? This cannot be undone. (Hide keeps it.)`)) return;
                  await run(() => adminApi.deleteWritingEntry(e.id), `Deleted “${e.title}”.`);
                }}
              />
            ))}
          </ul>
        )}
      </Panel>
    </div>
  );
}
