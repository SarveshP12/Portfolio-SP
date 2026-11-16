"use client";

import { useMemo, useState } from "react";
import type { EvaluationCurve, ModelEvaluation } from "@/types/case-study";
import { cn } from "@/lib/utils";
import { SubHeading } from "./primitives";

/* Fixed categorical order (validated on the dark surface): never cycled. */
const SERIES = ["var(--chart-1)", "var(--chart-2)"] as const;

/* ── Confusion matrix: one hue, light → dark by row share ── */
function ConfusionMatrix({ labels, values }: { labels: string[]; values: number[][] }) {
  const [hover, setHover] = useState<[number, number] | null>(null);
  return (
    <div>
      <div className="overflow-x-auto">
        <table className="border-separate border-spacing-[2px] text-xs">
          <caption className="sr-only">Confusion matrix — rows are actual classes, columns are predicted classes</caption>
          <thead>
            <tr>
              <th scope="col" className="p-1 text-left font-mono text-[0.5625rem] font-normal uppercase tracking-[0.1em] text-foreground-secondary">
                Actual ↓ / Predicted →
              </th>
              {labels.map((l) => (
                <th key={l} scope="col" className="min-w-14 p-1 font-normal text-foreground-secondary">
                  {l}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {values.map((row, r) => {
              const total = row.reduce((a, b) => a + b, 0) || 1;
              return (
                <tr key={labels[r]}>
                  <th scope="row" className="p-1 pr-3 text-left font-normal text-foreground-secondary">
                    {labels[r]}
                  </th>
                  {row.map((v, c) => {
                    const share = v / total;
                    const isHover = hover?.[0] === r && hover?.[1] === c;
                    return (
                      <td
                        key={c}
                        onMouseEnter={() => setHover([r, c])}
                        onMouseLeave={() => setHover(null)}
                        className={cn("h-12 rounded-[4px] text-center font-mono tabular-nums transition-shadow", isHover && "ring-2 ring-foreground/60")}
                        style={{ background: `color-mix(in srgb, var(--accent) ${Math.round(12 + share * 78)}%, var(--surface))` }}
                      >
                        <span className={share > 0.5 ? "text-foreground" : "text-foreground/80"}>{v}</span>
                      </td>
                    );
                  })}
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <p className="mt-2 h-4 text-[0.6875rem] text-foreground-secondary" aria-live="polite">
        {hover &&
          `Actual ${labels[hover[0]]}, predicted ${labels[hover[1]]}: ${values[hover[0]][hover[1]]} (${Math.round(
            (values[hover[0]][hover[1]] / (values[hover[0]].reduce((a, b) => a + b, 0) || 1)) * 100,
          )}% of row)`}
      </p>
    </div>
  );
}

/* ── Line chart: 2px lines, ≥8px markers, crosshair + tooltip, legend + direct labels ── */
const W = 420;
const H = 240;
const PAD = { l: 44, r: 64, t: 12, b: 36 };

function CurveChart({ curve }: { curve: EvaluationCurve }) {
  const series = curve.series.slice(0, SERIES.length);
  const [hoverX, setHoverX] = useState<number | null>(null);
  const [showTable, setShowTable] = useState(false);

  const { xMin, xMax, yMin, yMax, xs } = useMemo(() => {
    const pts = series.flatMap((s) => s.points);
    const xsAll = [...new Set(pts.map((p) => p.x))].sort((a, b) => a - b);
    const bounded = curve.kind !== "loss";
    return {
      xMin: bounded ? 0 : Math.min(...xsAll),
      xMax: bounded ? 1 : Math.max(...xsAll),
      yMin: bounded ? 0 : 0,
      yMax: bounded ? 1 : Math.max(...pts.map((p) => p.y)) * 1.1,
      xs: xsAll,
    };
  }, [series, curve.kind]);

  const sx = (x: number) => PAD.l + ((x - xMin) / (xMax - xMin || 1)) * (W - PAD.l - PAD.r);
  const sy = (y: number) => H - PAD.b - ((y - yMin) / (yMax - yMin || 1)) * (H - PAD.t - PAD.b);
  const ticks = [0, 0.25, 0.5, 0.75, 1];
  const fmt = (n: number) => (Math.abs(n) >= 10 ? n.toFixed(0) : n.toFixed(2));

  const onMove = (e: React.MouseEvent<SVGRectElement>) => {
    const box = e.currentTarget.getBoundingClientRect();
    const px = ((e.clientX - box.left) / box.width) * (W - PAD.l - PAD.r) + PAD.l;
    const nearest = xs.reduce((a, b) => (Math.abs(sx(b) - px) < Math.abs(sx(a) - px) ? b : a), xs[0]);
    setHoverX(nearest);
  };

  return (
    <figure className="rounded-xl border border-border bg-background/50 p-4">
      <figcaption className="flex flex-wrap items-baseline justify-between gap-2">
        <span className="text-sm font-medium text-foreground">{curve.title}</span>
        {curve.summary && <span className="font-mono text-xs text-foreground-secondary">{curve.summary}</span>}
      </figcaption>

      {series.length > 1 && (
        <ul className="mt-2 flex gap-4 text-xs text-foreground-secondary" aria-label="Legend">
          {series.map((s, i) => (
            <li key={s.name} className="inline-flex items-center gap-1.5">
              <span aria-hidden className="h-0.5 w-4 rounded-full" style={{ background: SERIES[i] }} />
              {s.name}
            </li>
          ))}
        </ul>
      )}

      <div className="relative mt-2">
        <svg viewBox={`0 0 ${W} ${H}`} className="w-full" role="img" aria-label={`${curve.title}: ${curve.yLabel} against ${curve.xLabel}`}>
          {/* recessive grid */}
          {ticks.map((t) => {
            const y = sy(yMin + t * (yMax - yMin));
            return (
              <g key={t}>
                <line x1={PAD.l} x2={W - PAD.r} y1={y} y2={y} stroke="var(--border)" strokeWidth={1} />
                <text x={PAD.l - 8} y={y + 3} textAnchor="end" fontSize={10} fill="var(--foreground-secondary)" className="font-mono">
                  {fmt(yMin + t * (yMax - yMin))}
                </text>
              </g>
            );
          })}
          {(curve.kind === "loss" ? xs : ticks.map((t) => xMin + t * (xMax - xMin))).map((x) => (
            <text key={x} x={sx(x)} y={H - PAD.b + 16} textAnchor="middle" fontSize={10} fill="var(--foreground-secondary)" className="font-mono">
              {fmt(x)}
            </text>
          ))}
          <text x={(PAD.l + W - PAD.r) / 2} y={H - 4} textAnchor="middle" fontSize={10} fill="var(--foreground-secondary)">
            {curve.xLabel}
          </text>
          <text x={10} y={(PAD.t + H - PAD.b) / 2} textAnchor="middle" fontSize={10} fill="var(--foreground-secondary)" transform={`rotate(-90 10 ${(PAD.t + H - PAD.b) / 2})`}>
            {curve.yLabel}
          </text>
          {curve.kind === "roc" && (
            <line x1={sx(0)} y1={sy(0)} x2={sx(1)} y2={sy(1)} stroke="var(--foreground-secondary)" strokeDasharray="3 4" strokeWidth={1} opacity={0.5} />
          )}

          {series.map((s, i) => {
            const d = s.points.map((p, j) => `${j ? "L" : "M"}${sx(p.x)},${sy(p.y)}`).join(" ");
            const last = s.points[s.points.length - 1];
            return (
              <g key={s.name}>
                <path d={d} fill="none" stroke={SERIES[i]} strokeWidth={2} strokeLinejoin="round" strokeLinecap="round" />
                {/* direct label at line end (text in ink, not series colour) */}
                <text x={sx(last.x) + 8} y={sy(last.y) + 3} fontSize={10} fill="var(--foreground-secondary)">
                  {s.name}
                </text>
              </g>
            );
          })}

          {hoverX !== null && (
            <g>
              <line x1={sx(hoverX)} x2={sx(hoverX)} y1={PAD.t} y2={H - PAD.b} stroke="var(--foreground-secondary)" strokeWidth={1} />
              {series.map((s, i) => {
                const p = s.points.find((q) => q.x === hoverX);
                return p ? <circle key={s.name} cx={sx(p.x)} cy={sy(p.y)} r={4.5} fill={SERIES[i]} stroke="var(--background)" strokeWidth={2} /> : null;
              })}
            </g>
          )}
          <rect
            x={PAD.l}
            y={PAD.t}
            width={W - PAD.l - PAD.r}
            height={H - PAD.t - PAD.b}
            fill="transparent"
            onMouseMove={onMove}
            onMouseLeave={() => setHoverX(null)}
          />
        </svg>

        {hoverX !== null && (
          <div
            className="pointer-events-none absolute top-1 -translate-x-1/2 rounded-md border border-border bg-background px-2.5 py-1.5 text-[0.6875rem] shadow-lg"
            style={{ left: `${(sx(hoverX) / W) * 100}%` }}
          >
            <p className="text-foreground-secondary">
              {curve.xLabel}: <span className="font-mono text-foreground">{fmt(hoverX)}</span>
            </p>
            {series.map((s, i) => {
              const p = s.points.find((q) => q.x === hoverX);
              return p ? (
                <p key={s.name} className="flex items-center gap-1.5 text-foreground-secondary">
                  <span aria-hidden className="size-2 rounded-full" style={{ background: SERIES[i] }} />
                  {s.name}: <span className="font-mono text-foreground">{fmt(p.y)}</span>
                </p>
              ) : null;
            })}
          </div>
        )}
      </div>

      <button type="button" aria-expanded={showTable} onClick={() => setShowTable((v) => !v)} className="mt-2 text-xs text-accent-secondary hover:underline">
        {showTable ? "Hide table" : "View as table"}
      </button>
      {showTable && (
        <div className="mt-2 overflow-x-auto">
          <table className="w-full text-left text-xs">
            <caption className="sr-only">{curve.title} data</caption>
            <thead className="text-foreground-secondary">
              <tr>
                <th scope="col" className="py-1 pr-4 font-normal">{curve.xLabel}</th>
                {series.map((s) => (
                  <th key={s.name} scope="col" className="py-1 pr-4 font-normal">{s.name}</th>
                ))}
              </tr>
            </thead>
            <tbody className="font-mono text-foreground/85">
              {xs.map((x) => (
                <tr key={x} className="border-t border-border/60">
                  <td className="py-1 pr-4">{fmt(x)}</td>
                  {series.map((s) => {
                    const p = s.points.find((q) => q.x === x);
                    return <td key={s.name} className="py-1 pr-4">{p ? fmt(p.y) : "—"}</td>;
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </figure>
  );
}

export function EvaluationSection({ evaluation }: { evaluation: ModelEvaluation }) {
  return (
    <div className="space-y-8">
      <p className="rounded-xl border border-border bg-surface/40 px-4 py-3 text-sm text-foreground/85">
        <span className="font-mono text-[0.625rem] uppercase tracking-[0.12em] text-foreground-secondary">Evaluation context · </span>
        {evaluation.context}
      </p>

      {(evaluation.metrics || evaluation.latency) && (
        <dl className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5">
          {evaluation.metrics?.map((m) => (
            <div key={m.name} className="rounded-xl border border-border bg-surface/40 p-4">
              <dt className="text-xs text-foreground-secondary">{m.name}</dt>
              <dd className="mt-1 font-mono text-lg text-foreground">{m.value}</dd>
            </div>
          ))}
          {evaluation.latency && (
            <div className="rounded-xl border border-border bg-surface/40 p-4">
              <dt className="text-xs text-foreground-secondary">Inference latency</dt>
              <dd className="mt-1 font-mono text-lg text-foreground">{evaluation.latency.value}</dd>
              <dd className="mt-0.5 text-[0.6875rem] text-foreground-secondary">{evaluation.latency.hardware}</dd>
            </div>
          )}
        </dl>
      )}

      <div className="grid gap-6 lg:grid-cols-2">
        {evaluation.confusionMatrix && (
          <div>
            <SubHeading>Confusion matrix</SubHeading>
            <div className="mt-4">
              <ConfusionMatrix labels={evaluation.confusionMatrix.labels} values={evaluation.confusionMatrix.values} />
            </div>
          </div>
        )}
        {evaluation.curves?.map((c) => (
          <CurveChart key={c.title} curve={c} />
        ))}
      </div>
    </div>
  );
}
