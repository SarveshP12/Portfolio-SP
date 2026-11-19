"use client";

import { useMemo, useRef, useState } from "react";
import type { ContributionCalendar, ContributionDay } from "@/types/content";
import { contributionLevel } from "@/data/activity";
import { HeatmapSweep } from "@/components/effects/HeatmapSweep";
import { cn } from "@/lib/utils";

const levelClass = ["bg-heat-0", "bg-heat-1", "bg-heat-2", "bg-heat-3", "bg-heat-4"] as const;
const weekdayLabels: [row: number, label: string][] = [
  [1, "Mon"],
  [3, "Wed"],
  [5, "Fri"],
];
const monthFmt = new Intl.DateTimeFormat("en-GB", { month: "short", timeZone: "UTC" });
const dayFmt = new Intl.DateTimeFormat("en-GB", { weekday: "short", day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });

const toDate = (iso: string) => new Date(`${iso}T00:00:00Z`);

/**
 * GitHub-style contribution calendar. Columns are weeks (oldest → newest),
 * rows are Sun → Sat. Cells stretch to the available width. Hover shows the
 * day's count; screen readers get a text summary instead of 371 cells.
 */
export function ContributionHeatmap({ calendar, sample }: { calendar: ContributionCalendar; sample: boolean }) {
  const { weeks } = calendar;
  const wrapRef = useRef<HTMLDivElement>(null);
  const [tip, setTip] = useState<{ day: ContributionDay; x: number; y: number } | null>(null);

  // Month label at the first week whose first day starts a new month.
  const months = useMemo(() => {
    const out: { col: number; label: string }[] = [];
    let prev = -1;
    weeks.forEach((week, w) => {
      const m = toDate(week[0].date).getUTCMonth();
      if (m !== prev) {
        out.push({ col: w, label: monthFmt.format(toDate(week[0].date)) });
        prev = m;
      }
    });
    // Drop a leading partial-month label that would collide with the next one.
    if (out.length > 1 && out[1].col - out[0].col < 3) out.shift();
    return out;
  }, [weeks]);

  const busiest = useMemo(
    () => weeks.flat().reduce((a, b) => (b.count > a.count ? b : a), { date: weeks[0][0].date, count: 0 }),
    [weeks],
  );
  // Only live data with an exact public/private split carries a private share.
  const privateTotal = useMemo(() => {
    if (calendar.private !== undefined) return calendar.private;
    const days = weeks.flat();
    return days.some((d) => d.private !== undefined) ? days.reduce((sum, d) => sum + (d.private ?? 0), 0) : null;
  }, [calendar.private, weeks]);
  const first = weeks[0][0].date;
  const last = weeks.at(-1)!.at(-1)!.date;

  const onHover = (e: React.MouseEvent) => {
    const el = (e.target as HTMLElement).closest<HTMLElement>("[data-w]");
    const wrap = wrapRef.current;
    if (!el || !wrap) return setTip(null);
    const day = weeks[Number(el.dataset.w)][Number(el.dataset.d)];
    const r = el.getBoundingClientRect();
    const box = wrap.getBoundingClientRect();
    setTip({ day, x: r.left - box.left + r.width / 2, y: r.top - box.top });
  };

  return (
    <div ref={wrapRef} className="relative">
      <p className="sr-only">
        {sample ? "Sample data. " : ""}
        {calendar.total} contributions
        {privateTotal !== null ? ` (${calendar.total - privateTotal} public, ${privateTotal} private)` : ""} between {dayFmt.format(toDate(first))} and {dayFmt.format(toDate(last))}. Busiest day:{" "}
        {dayFmt.format(toDate(busiest.date))} with {busiest.count}.
      </p>

      <HeatmapSweep className="w-full">
        <div
          aria-hidden
          onMouseOver={onHover}
          onMouseLeave={() => setTip(null)}
          className="grid gap-[2px] sm:gap-[3px]"
          style={{
            gridTemplateColumns: `1.75rem repeat(${weeks.length}, minmax(0, 1fr))`,
            gridTemplateRows: `auto repeat(7, auto)`,
          }}
        >
          {months.map((m) => (
            <span
              key={`${m.col}-${m.label}`}
              className="pb-1 font-mono text-[0.625rem] leading-none text-foreground-secondary"
              style={{ gridColumn: `${m.col + 2} / span 4`, gridRow: 1 }}
            >
              {m.label}
            </span>
          ))}
          {weekdayLabels.map(([row, label]) => (
            <span
              key={label}
              className="self-center font-mono text-[0.5625rem] leading-none text-foreground-secondary/80"
              style={{ gridColumn: 1, gridRow: row + 2 }}
            >
              {label}
            </span>
          ))}
          {weeks.map((week, w) =>
            week.map((day, d) => (
              <span
                key={day.date}
                data-w={w}
                data-d={d}
                className={cn(
                  "aspect-square rounded-[2px] transition-[outline-color] duration-150 outline outline-1 -outline-offset-1 outline-transparent hover:outline-foreground/60",
                  levelClass[contributionLevel(day.count)],
                )}
                style={{ gridColumn: w + 2, gridRow: d + 2 }}
              />
            )),
          )}
        </div>
      </HeatmapSweep>

      {tip && (
        <div
          role="presentation"
          className="pointer-events-none absolute z-20 -translate-x-1/2 -translate-y-full whitespace-nowrap rounded-md border border-border bg-background px-2.5 py-1.5 text-xs text-foreground shadow-lg"
          style={{ left: tip.x, top: tip.y - 6 }}
        >
          <span className="font-medium">
            {tip.day.count === 0 ? "No" : tip.day.count} contribution{tip.day.count === 1 ? "" : "s"}
          </span>
          {tip.day.private !== undefined && tip.day.count > 0 && (
            <span className="text-foreground-secondary">
              {" "}
              ({tip.day.count - tip.day.private} public · {tip.day.private} private)
            </span>
          )}
          <span className="text-foreground-secondary"> · {dayFmt.format(toDate(tip.day.date))}</span>
          {sample && <span className="ml-1.5 font-mono text-[0.625rem] uppercase text-status-pending">sample</span>}
        </div>
      )}

      <div className="mt-3 flex flex-wrap items-center justify-between gap-3 text-[0.6875rem] text-foreground-secondary">
        <p>
          <span className="font-mono text-foreground">{calendar.total.toLocaleString("en-GB")}</span> contributions ·{" "}
          {privateTotal !== null && (
            <>
              {(calendar.total - privateTotal).toLocaleString("en-GB")} public · {privateTotal.toLocaleString("en-GB")} private ·{" "}
            </>
          )}
          {monthFmt.format(toDate(first))} {toDate(first).getUTCFullYear()} – {monthFmt.format(toDate(last))} {toDate(last).getUTCFullYear()}
        </p>
        <div className="flex items-center gap-1.5 font-mono" aria-hidden>
          <span>Less</span>
          {levelClass.map((cls) => (
            <span key={cls} className={cn("size-2.5 rounded-[2px]", cls)} />
          ))}
          <span>More</span>
        </div>
      </div>
    </div>
  );
}
