import { ArrowLeft, ArrowRight, ArrowUpRight, Award, ExternalLink, FlaskConical } from "lucide-react";
import type { Metadata } from "next";
import dynamic from "next/dynamic";
import Link from "next/link";
import { notFound } from "next/navigation";
import type { ReactNode } from "react";
import { getCaseStudyNeighbours, getCaseStudyPage } from "@/data/case-studies";
import { projects, projectStatusLabel } from "@/data/projects";
import { technologies } from "@/data/technologies";
import type { CaseStudy } from "@/types/case-study";
import type { Technology, TechnologyId } from "@/types/content";
import type { AssistantSection } from "@/lib/project-assistant";
import { Reveal } from "@/components/effects/Reveal";
import { Stagger, StaggerItem } from "@/components/effects/Stagger";
import { ProjectVisual } from "@/components/content/ProjectVisual";
import { SpecialisationBadge } from "@/components/ui/Badge";
import { GitHubIcon } from "@/components/ui/BrandIcons";
import { ButtonLink, DisabledAction } from "@/components/ui/Button";
import { Container } from "@/components/ui/Container";
import { Eyebrow } from "@/components/ui/Section";
import { CaseStudyToc } from "@/components/case-study/CaseStudyToc";
import { DatabaseExplorer } from "@/components/case-study/DatabaseExplorer";
import { DecisionList, ImplementationExplorer, ImplementationGrid, ProgressList } from "@/components/case-study/DetailSections";
import { ProjectAssistant } from "@/components/case-study/ProjectAssistant";
import { WorkflowExplorer } from "@/components/case-study/WorkflowExplorer";
import { BasisBadge, Chip, CsSection, SubHeading } from "@/components/case-study/primitives";
import { PublishedDocumentation } from "@/components/documentation/PublishedDocumentation";
import { getPublishedDocumentation } from "@/lib/github-repositories";
import { getRepositoryForProject } from "@/lib/portfolio-projects";
import { getPublicProgress } from "@/lib/project-progress";
import { VerifiedProgress } from "@/components/case-study/VerifiedProgress";

type Params = Promise<{ slug: string }>;

/* Heavy client explorers are code-split: React Flow (+ its CSS) and the
   evaluation charts load only on pages that actually render them. */
const DiagramSkeleton = () => <div className="h-[22rem] animate-pulse rounded-2xl border border-border bg-surface/30 sm:h-[26rem]" />;
const ArchitectureExplorer = dynamic(() => import("@/components/case-study/ArchitectureExplorer").then((m) => m.ArchitectureExplorer), {
  loading: DiagramSkeleton,
});
const EvaluationSection = dynamic(() => import("@/components/case-study/EvaluationSection").then((m) => m.EvaluationSection), {
  loading: DiagramSkeleton,
});
const registry: Record<TechnologyId, Technology> = technologies;

/** Real projects only — the dev fixture is never pre-rendered. */
export function generateStaticParams() {
  return projects.map((p) => ({ slug: p.slug }));
}

export async function generateMetadata({ params }: { params: Params }): Promise<Metadata> {
  const { slug } = await params;
  const page = getCaseStudyPage(slug);
  if (!page) return { title: "Project not found" };
  return { title: page.project.title, description: page.project.description, robots: page.fixture ? { index: false } : undefined };
}

/** One entry per section the page can show. `render` returns null when the data isn't there. */
type SectionDef = { id: string; label: string; title: string; keywords: string[]; intro?: string; aside?: ReactNode; body: ReactNode | null };

function buildSections(cs: CaseStudy | null, fallback: { description: string; overview: string | null; concepts: string[] }): SectionDef[] {
  const o = cs?.overview;
  const hasOverview = !!o || !!fallback.overview || fallback.concepts.length > 0;

  return [
    {
      id: "overview",
      label: "Overview",
      title: "Project overview",
      keywords: ["problem", "why", "goal", "objective", "feature", "who", "user", "what"],
      body: hasOverview ? (
        <div className="space-y-10">
          <div className="grid gap-8 md:grid-cols-2">
            {[
              ["Problem", o?.problem],
              ["Motivation", o?.motivation],
              ["Proposed solution", o?.solution ?? fallback.overview ?? fallback.description],
              ["Users & application area", o?.audience],
            ]
              .filter((x): x is [string, string] => !!x[1])
              .map(([label, text]) => (
                <div key={label}>
                  <SubHeading>{label}</SubHeading>
                  <p className="mt-3 text-[0.9375rem] leading-relaxed text-foreground/85">{text}</p>
                </div>
              ))}
          </div>
          {o?.objectives && (
            <div>
              <SubHeading>Objectives</SubHeading>
              <ol className="mt-3 grid gap-2 md:grid-cols-2">
                {o.objectives.map((x, i) => (
                  <li key={x} className="flex gap-3 text-sm text-foreground/85">
                    <span aria-hidden className="font-mono text-xs text-accent-secondary">{String(i + 1).padStart(2, "0")}</span>
                    {x}
                  </li>
                ))}
              </ol>
            </div>
          )}
          {o?.features ? (
            <div>
              <SubHeading>Key features</SubHeading>
              <ul className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
                {o.features.map((f) => (
                  <li key={f.title} className="rounded-xl border border-border bg-surface/40 p-4">
                    <p className="text-sm font-medium text-foreground">{f.title}</p>
                    <p className="mt-1 text-xs leading-relaxed text-foreground-secondary">{f.description}</p>
                  </li>
                ))}
              </ul>
            </div>
          ) : (
            fallback.concepts.length > 0 && (
              <div>
                <SubHeading>Concepts explored</SubHeading>
                <p className="mt-3 flex flex-wrap gap-1.5">
                  {fallback.concepts.map((c) => (
                    <Chip key={c}>{c}</Chip>
                  ))}
                </p>
              </div>
            )
          )}
        </div>
      ) : null,
    },
    {
      id: "implementation",
      label: "Implementation",
      title: "Technical implementation",
      keywords: ["stack", "frontend", "backend", "database", "deploy", "api", "framework", "tech"],
      body: cs?.implementation?.length ? <ImplementationGrid blocks={cs.implementation} /> : null,
    },
    {
      id: "architecture",
      label: "Architecture",
      title: "Architecture explorer",
      keywords: ["architecture", "component", "system", "structure", "design", "how does", "fit"],
      intro: cs?.architecture?.caption,
      aside: cs?.architecture ? <BasisBadge basis={cs.architecture.basis} withNote /> : undefined,
      body: cs?.architecture ? <ArchitectureExplorer diagram={cs.architecture} /> : null,
    },
    {
      id: "database",
      label: "Database",
      title: "Database explorer",
      keywords: ["database", "schema", "table", "entity", "store", "sql"],
      aside: cs?.database ? <BasisBadge basis={cs.database.basis} withNote /> : undefined,
      body: cs?.database ? <DatabaseExplorer schema={cs.database} /> : null,
    },
    {
      id: "workflows",
      label: "Workflows",
      title: "Workflow explorer",
      keywords: ["flow", "workflow", "pipeline", "request", "step", "process", "find", "estimate"],
      body: cs?.workflows?.length ? <WorkflowExplorer workflows={cs.workflows} /> : null,
    },
    {
      id: "code",
      label: "Code",
      title: "Implementation explorer",
      keywords: ["module", "file", "endpoint", "dependency", "test", "code"],
      aside: cs?.details ? <BasisBadge basis={cs.details.basis} withNote /> : undefined,
      body: cs?.details ? <ImplementationExplorer details={cs.details} /> : null,
    },
    {
      id: "progress",
      label: "Progress",
      title: "Development progress",
      intro: "Status per feature, with evidence where it exists. No percentages — a feature is only marked complete when it can be shown.",
      keywords: ["progress", "status", "done", "complete", "finished", "built"],
      body: cs?.progress?.length ? <ProgressList features={cs.progress} /> : null,
    },
    {
      id: "decisions",
      label: "Decisions",
      title: "Engineering decisions",
      keywords: ["decision", "why", "choose", "chose", "trade", "alternative", "instead"],
      body: cs?.decisions?.length ? <DecisionList decisions={cs.decisions} /> : null,
    },
    {
      id: "evaluation",
      label: "Evaluation",
      title: "Model evaluation",
      intro: "Measured results only, always with the dataset and protocol they came from.",
      keywords: ["accuracy", "metric", "precision", "recall", "f1", "evaluation", "performance", "latency", "loss", "uncertainty"],
      aside: cs?.evaluation ? <BasisBadge basis={cs.evaluation.basis} withNote /> : undefined,
      body: cs?.evaluation ? <EvaluationSection evaluation={cs.evaluation} /> : null,
    },
  ];
}

export default async function ProjectPage({ params }: { params: Params }) {
  const { slug } = await params;
  const page = getCaseStudyPage(slug);
  if (!page) notFound();
  const { project, caseStudy, fixture } = page;
  const { previous, next } = getCaseStudyNeighbours(slug);

  // Generated documentation appears only after it has been approved and published in /admin.
  const repository = fixture ? null : await getRepositoryForProject(project);
  const docs = repository?.has_documentation ? await getPublishedDocumentation(repository.id) : null;

  // Verified progress: only admin-approved, public features (never raw suggestions or internal notes).
  const verified = fixture ? null : await getPublicProgress(slug);

  const all = buildSections(caseStudy, project);
  if (verified && verified.features.length + verified.milestones.length > 0) {
    const section = all.find((s) => s.id === "progress");
    if (section) {
      section.intro =
        "Statuses are suggested from repository evidence — code, tests, CI and activity — and shown only after the author has reviewed them.";
      section.body = <VerifiedProgress progress={verified} />;
    }
  }
  if (docs) {
    all.push({
      id: "technical-documentation",
      label: "Technical docs",
      title: "Technical documentation",
      keywords: ["architecture", "api", "endpoint", "database", "model", "install", "deploy", "code", "documentation"],
      intro: "Generated from the repository source and reviewed before publishing. Each statement links to its evidence.",
      body: <PublishedDocumentation doc={docs} />,
    });
  }
  const shown = all.filter((s) => s.body !== null);
  const missing = all.filter((s) => s.body === null);
  const assistantSections: AssistantSection[] = shown.map((s) => ({ id: s.id, label: s.label, keywords: s.keywords }));
  const suggestions = caseStudy?.assistant?.suggestedQuestions ?? [
    `What problem does ${project.title} solve?`,
    "Which technologies does it use?",
    "What is the current status?",
  ];
  const toc = [...shown.map((s) => ({ id: s.id, label: s.label })), { id: "assistant", label: "Ask the project" }];

  return (
    <article>
      {/* ── Hero ── */}
      <header className="relative border-b border-border/60 pb-12 pt-[calc(var(--nav-height)+2.5rem)] sm:pt-[calc(var(--nav-height)+3.5rem)]">
        <Container>
          <div className="flex flex-wrap items-center justify-between gap-3">
            <ButtonLink href="/projects" variant="ghost" size="sm" className="-ml-4">
              <ArrowLeft aria-hidden className="size-4" />
              Back to projects
            </ButtonLink>
            {fixture && (
              <span className="inline-flex items-center gap-2 rounded-full border border-dashed border-danger/60 bg-danger/10 px-3 py-1 font-mono text-[0.625rem] uppercase tracking-[0.12em] text-danger">
                <FlaskConical aria-hidden className="size-3.5" /> Development fixture · not a real project
              </span>
            )}
          </div>

          <div className="mt-8 grid gap-10 lg:grid-cols-[minmax(0,1.1fr)_minmax(0,1fr)] lg:items-end">
            <Stagger trigger="mount" stagger={0.08} delay={0.1}>
              <StaggerItem variant="left">
                <Eyebrow>{project.category}</Eyebrow>
              </StaggerItem>
              <StaggerItem>
                <h1 className="mt-5 text-display-lg font-medium text-foreground">{project.title}</h1>
              </StaggerItem>
              <StaggerItem as="p" className="mt-5 max-w-xl text-lead text-foreground-secondary">
                {project.description}
              </StaggerItem>
              <StaggerItem>
                <div className="mt-6 flex flex-wrap items-center gap-2">
                  <SpecialisationBadge id={project.specialisation} full />
                  {project.status && (
                    <span className="inline-flex items-center gap-1.5 rounded-full border border-border px-2.5 py-1 font-mono text-[0.6875rem] uppercase tracking-[0.1em] text-foreground-secondary">
                      <span aria-hidden className="size-1.5 rounded-full bg-status-active" />
                      {projectStatusLabel[project.status]}
                    </span>
                  )}
                  {project.year && <span className="font-mono text-xs text-foreground-secondary">{project.year}</span>}
                </div>
              </StaggerItem>
              {project.recognition && (
                <StaggerItem>
                  <p className="mt-4 inline-flex items-center gap-2 text-sm text-foreground/85">
                    <Award aria-hidden className="size-4 text-accent-secondary" />
                    {project.recognition.label}
                  </p>
                </StaggerItem>
              )}
              <StaggerItem>
                <div className="mt-6 flex flex-wrap gap-3">
                  {project.githubUrl ? (
                    <ButtonLink href={project.githubUrl} size="md">
                      <GitHubIcon className="size-4" /> View source <ArrowUpRight aria-hidden className="size-4" />
                    </ButtonLink>
                  ) : (
                    <DisabledAction size="md" note="Not public">
                      <GitHubIcon className="size-4" /> Source
                    </DisabledAction>
                  )}
                  {project.liveDemoUrl && (
                    <ButtonLink href={project.liveDemoUrl} variant="secondary" size="md">
                      <ExternalLink aria-hidden className="size-4" /> Live demo
                    </ButtonLink>
                  )}
                </div>
              </StaggerItem>
            </Stagger>

            <Reveal variant="scale" delay={0.15}>
              <ProjectVisual project={project} sizes="(min-width: 1024px) 45vw, 100vw" className="aspect-[16/10] rounded-[1.5rem] border border-border" />
            </Reveal>
          </div>

          <div className="mt-10 border-t border-border pt-5">
            <p className="font-mono text-[0.625rem] uppercase tracking-[0.14em] text-foreground-secondary">Technologies</p>
            {project.technologies.length > 0 ? (
              <ul className="mt-3 flex flex-wrap gap-1.5">
                {project.technologies.map((t) => (
                  <li key={t}>
                    <Chip>{registry[t]?.label ?? t}</Chip>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="mt-2 text-sm text-foreground-secondary/70">To be added.</p>
            )}
          </div>
        </Container>
      </header>

      {/* ── Body ── */}
      <Container className="py-12 sm:py-16">
        <div className="lg:grid lg:grid-cols-[12rem_minmax(0,1fr)] lg:gap-12">
          {/* Mobile: `contents` so the TOC strip can stay pinned across the whole body. */}
          <aside className="max-lg:contents lg:sticky lg:top-[calc(var(--nav-height)+2rem)] lg:self-start">
            <CaseStudyToc items={toc} />
          </aside>

          <div className="mt-8 space-y-16 lg:mt-0">
            {shown.map((s, i) => (
              <CsSection key={s.id} id={s.id} index={i + 1} title={s.title} intro={s.intro} aside={s.aside}>
                {s.body}
              </CsSection>
            ))}

            <CsSection id="assistant" index={shown.length + 1} title="Ask the project" intro="Answers come only from this project's approved documentation, with citations to the source.">
              <ProjectAssistant slug={project.slug} projectTitle={project.title} suggestions={suggestions} sections={assistantSections} />
            </CsSection>

            {(missing.length > 0 || caseStudy?.links?.length) && (
              <div className="grid gap-6 border-t border-border pt-10 md:grid-cols-2">
                {missing.length > 0 && (
                  <div className="rounded-2xl border border-dashed border-border p-5">
                    <p className="font-mono text-eyebrow uppercase text-foreground-secondary">Documentation status</p>
                    <p className="mt-2 text-sm text-foreground-secondary">Not documented yet (some may not apply to this project):</p>
                    <ul className="mt-3 flex flex-wrap gap-1.5">
                      {missing.map((m) => (
                        <li key={m.id}>
                          <span className="rounded-md border border-dashed border-border px-2 py-0.5 text-xs text-foreground-secondary">{m.title}</span>
                        </li>
                      ))}
                    </ul>
                  </div>
                )}
                {caseStudy?.links && caseStudy.links.length > 0 && (
                  <div className="rounded-2xl border border-border p-5">
                    <p className="font-mono text-eyebrow uppercase text-foreground-secondary">External links</p>
                    <ul className="mt-3 space-y-2">
                      {caseStudy.links.map((l) => (
                        <li key={l.href}>
                          <a href={l.href} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-1 text-sm text-accent-secondary hover:underline">
                            {l.label} <ArrowUpRight aria-hidden className="size-3.5" />
                          </a>
                        </li>
                      ))}
                    </ul>
                  </div>
                )}
              </div>
            )}
          </div>
        </div>
      </Container>

      {/* ── Previous / next ── */}
      {(previous || next) && (
        <nav aria-label="More projects" className="border-t border-border/60">
          <Container className="grid gap-4 py-12 sm:grid-cols-2">
            {[
              { p: previous, label: "Previous project", align: "start" as const },
              { p: next, label: "Next project", align: "end" as const },
            ].map(({ p, label, align }) =>
              p ? (
                <Link
                  key={label}
                  href={`/projects/${p.slug}`}
                  className={`group flex flex-col gap-2 rounded-[1.5rem] border border-border bg-surface/40 p-6 transition-colors hover:border-accent/50 ${align === "end" ? "sm:items-end sm:text-right" : ""}`}
                >
                  <span className="flex items-center gap-2 font-mono text-eyebrow uppercase text-foreground-secondary">
                    {align === "start" && <ArrowLeft aria-hidden className="size-3.5 transition-transform group-hover:-translate-x-1" />}
                    {label}
                    {align === "end" && <ArrowRight aria-hidden className="size-3.5 transition-transform group-hover:translate-x-1" />}
                  </span>
                  <span className="font-display text-xl font-semibold text-foreground">{p.title}</span>
                  <span className="text-sm text-foreground-secondary">{p.category}</span>
                </Link>
              ) : (
                <span key={label} aria-hidden className="hidden sm:block" />
              ),
            )}
          </Container>
        </nav>
      )}
    </article>
  );
}
