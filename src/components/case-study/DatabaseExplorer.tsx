import { KeyRound, Link2 } from "lucide-react";
import type { DatabaseSchema } from "@/types/case-study";
import { cn } from "@/lib/utils";
import { MermaidDiagram } from "./MermaidDiagram";
import { SubHeading } from "./primitives";

const safe = (s: string) => s.replace(/[^A-Za-z0-9_]/g, "_");

/** Builds Mermaid ER source from the structured schema — never hand-written, so it can't drift from the tables. */
function toErDiagram(schema: DatabaseSchema) {
  const lines = ["erDiagram"];
  for (const t of schema.tables) {
    lines.push(`  ${safe(t.name)} {`);
    for (const f of t.fields) lines.push(`    ${safe(f.type)} ${safe(f.name)}${f.key ? ` ${f.key}` : ""}`);
    lines.push("  }");
  }
  for (const r of schema.relations) lines.push(`  ${safe(r.from)} ${r.cardinality} ${safe(r.to)} : "${r.label.replace(/"/g, "'")}"`);
  return lines.join("\n");
}

const keyStyle = { PK: "text-spec-generative-soft", FK: "text-accent-secondary", UK: "text-spec-engineering-soft" } as const;

export function DatabaseExplorer({ schema }: { schema: DatabaseSchema }) {
  return (
    <div className="space-y-8">
      <MermaidDiagram code={toErDiagram(schema)} label={`Entity relationship diagram with ${schema.tables.length} tables`} />

      <div>
        <SubHeading>Tables{schema.engine && <span className="normal-case tracking-normal text-foreground-secondary/70"> · {schema.engine}</span>}</SubHeading>
        <div className="mt-4 grid gap-4 md:grid-cols-2">
          {schema.tables.map((t) => (
            <div key={t.name} className="overflow-hidden rounded-xl border border-border bg-surface/40">
              <div className="border-b border-border px-4 py-3">
                <p className="font-mono text-sm font-medium text-foreground">{t.name}</p>
                {t.description && <p className="mt-0.5 text-xs text-foreground-secondary">{t.description}</p>}
              </div>
              <table className="w-full text-left text-xs">
                <caption className="sr-only">Fields of {t.name}</caption>
                <thead className="text-foreground-secondary">
                  <tr>
                    <th scope="col" className="px-4 py-2 font-mono font-normal uppercase tracking-[0.1em]">Field</th>
                    <th scope="col" className="px-4 py-2 font-mono font-normal uppercase tracking-[0.1em]">Type</th>
                    <th scope="col" className="px-4 py-2 font-mono font-normal uppercase tracking-[0.1em]">Key</th>
                  </tr>
                </thead>
                <tbody>
                  {t.fields.map((f) => (
                    <tr key={f.name} className="border-t border-border/60">
                      <td className="px-4 py-2 font-mono text-foreground">
                        {f.name}
                        {f.nullable && <span className="text-foreground-secondary/70">?</span>}
                        {f.note && <span className="block font-sans text-[0.6875rem] text-foreground-secondary">{f.note}</span>}
                      </td>
                      <td className="px-4 py-2 font-mono text-foreground-secondary">{f.type}</td>
                      <td className="px-4 py-2">
                        {f.key && (
                          <span className={cn("inline-flex items-center gap-1 font-mono", keyStyle[f.key])}>
                            {f.key === "FK" ? <Link2 aria-hidden className="size-3" /> : <KeyRound aria-hidden className="size-3" />}
                            {f.key}
                          </span>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ))}
        </div>
      </div>

      <div className="grid gap-6 md:grid-cols-2">
        {schema.relations.length > 0 && (
          <div>
            <SubHeading>Relationships</SubHeading>
            <ul className="mt-3 space-y-2 text-sm text-foreground/85">
              {schema.relations.map((r) => (
                <li key={`${r.from}-${r.to}-${r.label}`} className="font-mono text-xs">
                  {r.from} <span className="text-accent-secondary">{r.cardinality}</span> {r.to}
                  <span className="font-sans text-foreground-secondary"> — {r.label}</span>
                </li>
              ))}
            </ul>
          </div>
        )}
        {schema.constraints && schema.constraints.length > 0 && (
          <div>
            <SubHeading>Constraints</SubHeading>
            <ul className="mt-3 space-y-2">
              {schema.constraints.map((c) => (
                <li key={c} className="flex gap-2 text-xs text-foreground/80">
                  <span aria-hidden className="mt-1.5 size-1 shrink-0 rounded-full bg-accent-secondary" />
                  {c}
                </li>
              ))}
            </ul>
          </div>
        )}
      </div>
    </div>
  );
}
