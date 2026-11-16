import { Badge } from "@/components/ui/Badge";
import type { Dependency, RepositoryProfile, TechnologyFinding } from "@/types/admin";

const CATEGORY_LABELS: Record<string, string> = {
  frontend: "Frontend",
  backend: "Backend",
  database: "Databases",
  orm: "ORM & migrations",
  ai_ml: "AI / ML",
  integration: "External integrations",
  testing: "Testing",
  build: "Build",
  deployment: "Deployment",
  ci: "CI/CD",
  styling: "Styling",
  mobile: "Mobile",
  tooling: "Tooling",
};
const CATEGORY_ORDER = Object.keys(CATEGORY_LABELS);

function Heading({ children }: { children: string }) {
  return <h3 className="font-mono text-eyebrow uppercase text-foreground-secondary">{children}</h3>;
}

function TechChip({ tech }: { tech: TechnologyFinding }) {
  const evidence = tech.evidence.map((e) => `${e.path} (${e.via})`).join("\n");
  return (
    <li title={`Evidence:\n${evidence}`}>
      <Badge className="normal-case tracking-[0.02em]">{tech.name}</Badge>
    </li>
  );
}

/** Evidence-backed repository profile. Hover a technology to see the files that prove it. */
export function ProfileOverview({ profile, dependencies }: { profile: RepositoryProfile; dependencies: Dependency[] | null }) {
  const byCategory = new Map<string, TechnologyFinding[]>();
  for (const t of profile.technologies) byCategory.set(t.category, [...(byCategory.get(t.category) ?? []), t]);
  const categories = [...byCategory.keys()].sort((a, b) => CATEGORY_ORDER.indexOf(a) - CATEGORY_ORDER.indexOf(b));
  const langs = profile.languages.filter((l) => l.percentage !== null);

  return (
    <div className="space-y-8">
      {langs.length > 0 && (
        <div>
          <Heading>Languages</Heading>
          <div className="mt-3 flex h-2 overflow-hidden rounded-full bg-background" aria-hidden>
            {langs.map((l, i) => (
              <span
                key={l.name}
                style={{ width: `${l.percentage}%`, opacity: Math.max(0.35, 1 - i * 0.15) }}
                className="h-full border-r border-background bg-accent-secondary last:border-0"
              />
            ))}
          </div>
          <ul className="mt-3 flex flex-wrap gap-x-4 gap-y-1 text-sm text-foreground-secondary">
            {profile.languages.map((l) => (
              <li key={l.name}>
                <span className="text-foreground">{l.name}</span> {l.percentage !== null ? `${l.percentage}%` : `${l.files} files`}
              </li>
            ))}
          </ul>
        </div>
      )}

      <div className="grid gap-6 sm:grid-cols-2">
        {categories.map((c) => (
          <div key={c}>
            <Heading>{CATEGORY_LABELS[c] ?? c}</Heading>
            <ul className="mt-3 flex flex-wrap gap-2">
              {byCategory.get(c)!.map((t) => (
                <TechChip key={t.name} tech={t} />
              ))}
            </ul>
          </div>
        ))}
        {categories.length === 0 && <p className="text-sm text-foreground-secondary">No technologies detected from parsed files.</p>}
      </div>

      <div>
        <Heading>{`API entry points (${profile.api_entry_points.length})`}</Heading>
        {profile.api_entry_points.length === 0 ? (
          <p className="mt-2 text-sm text-foreground-secondary">None detected.</p>
        ) : (
          <ul className="mt-3 max-h-72 space-y-1 overflow-y-auto font-mono text-xs">
            {profile.api_entry_points.map((e, i) => (
              <li key={i} className="flex flex-wrap gap-x-3 text-foreground-secondary">
                <span className="w-14 text-accent-secondary">{e.method}</span>
                <span className="text-foreground">{e.path}</span>
                <span>
                  {e.file}
                  {e.line ? `:${e.line}` : ""} · {e.framework} · {e.detected_by}
                </span>
              </li>
            ))}
          </ul>
        )}
        {profile.api_definitions.length > 0 && (
          <p className="mt-2 text-xs text-foreground-secondary">API definitions: {profile.api_definitions.join(", ")}</p>
        )}
      </div>

      <div>
        <Heading>{`Application entry points (${profile.app_entry_points.length})`}</Heading>
        {profile.app_entry_points.length === 0 ? (
          <p className="mt-2 text-sm text-foreground-secondary">None detected.</p>
        ) : (
          <ul className="mt-3 space-y-1 text-xs">
            {profile.app_entry_points.map((e, i) => (
              <li key={i} className="text-foreground-secondary">
                <span className="text-foreground">{e.kind}</span> — <code className="font-mono">{e.detail}</code>{" "}
                <span className="font-mono">({e.file}{e.line ? `:${e.line}` : ""})</span>
              </li>
            ))}
          </ul>
        )}
      </div>

      <div className="grid gap-6 sm:grid-cols-3">
        <div>
          <Heading>Tests</Heading>
          <p className="mt-2 text-sm text-foreground-secondary">
            {profile.tests.files} test files
            {profile.tests.directories.length > 0 && <> in {profile.tests.directories.join(", ")}</>}
          </p>
        </div>
        <div>
          <Heading>Database artefacts</Heading>
          <ul className="mt-2 space-y-0.5 text-sm text-foreground-secondary">
            {profile.database.migrations.map((m) => (
              <li key={m.directory}>
                <code className="font-mono text-xs">{m.directory}</code> · {m.files} migrations
              </li>
            ))}
            {profile.database.schemas.slice(0, 5).map((s) => (
              <li key={s}><code className="font-mono text-xs">{s}</code></li>
            ))}
            {profile.database.migrations.length === 0 && profile.database.schemas.length === 0 && <li>None found.</li>}
          </ul>
        </div>
        <div>
          <Heading>CI/CD workflows</Heading>
          <ul className="mt-2 space-y-0.5 text-sm text-foreground-secondary">
            {profile.ci.map((w) => (
              <li key={w.path}>
                <span className="text-foreground">{w.name}</span>
                {w.triggers.length > 0 && <> · {w.triggers.join(", ")}</>}
              </li>
            ))}
            {profile.ci.length === 0 && <li>None found.</li>}
          </ul>
        </div>
      </div>

      {profile.deployment.length > 0 && (
        <div>
          <Heading>Build & deployment configuration</Heading>
          <ul className="mt-2 flex flex-wrap gap-x-4 gap-y-1 font-mono text-xs text-foreground-secondary">
            {profile.deployment.map((d) => (
              <li key={d.path}>
                {d.path}
                {d.base_images && <> ({d.base_images.join(", ")})</>}
              </li>
            ))}
          </ul>
        </div>
      )}

      {dependencies && dependencies.length > 0 && (
        <details>
          <summary className="cursor-pointer font-mono text-eyebrow uppercase text-foreground-secondary">
            {`Declared dependencies (${dependencies.length})`}
          </summary>
          <div className="mt-3 max-h-80 overflow-y-auto">
            <table className="w-full text-left text-xs">
              <tbody className="divide-y divide-border">
                {dependencies.map((d) => (
                  <tr key={`${d.manifest_path}:${d.ecosystem}:${d.name}:${d.dependency_type}`}>
                    <td className="py-1 pr-3 font-mono text-foreground">{d.name}</td>
                    <td className="py-1 pr-3 font-mono text-foreground-secondary">{d.version_spec ?? "—"}</td>
                    <td className="py-1 pr-3 text-foreground-secondary">{d.dependency_type}</td>
                    <td className="py-1 font-mono text-foreground-secondary">{d.manifest_path}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </details>
      )}

      {profile.notes.length > 0 && (
        <details className="text-xs text-foreground-secondary">
          <summary className="cursor-pointer">Analysis notes ({profile.notes.length})</summary>
          <ul className="mt-1 list-disc pl-5">
            {profile.notes.map((n, i) => (
              <li key={i}>{n}</li>
            ))}
          </ul>
        </details>
      )}
    </div>
  );
}
