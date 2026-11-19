import { ArrowUpRight } from "lucide-react";
import { activitySection, engineeringActivity } from "@/data/activity";
import { profile } from "@/data/profile";
import { Reveal } from "@/components/effects/Reveal";
import { Stagger, StaggerItem } from "@/components/effects/Stagger";
import { Eyebrow, SectionWrapper } from "@/components/ui/Section";
import { ActivityTimeline } from "./activity/ActivityTimeline";
import { ContributionHeatmap } from "./activity/ContributionHeatmap";
import { EngineeringStats } from "./activity/EngineeringStats";
import { RepositoryCards } from "./activity/RepositoryCards";
import { getLiveActivity } from "@/lib/engineering-activity";

const panel = "rounded-2xl border border-border bg-surface/50 p-5 lg:p-[clamp(0.875rem,2.2vh,1.5rem)]";
const panelLabel = "font-mono text-eyebrow uppercase text-foreground-secondary";

/**
 * Engineering Activity. On desktop the whole section fits one screen:
 * header, stat strip, then heatmap + repositories beside the timeline.
 * Real data comes from the backend (public repositories selected in /admin
 * only). Without it the section falls back to `data/activity.ts`, whose
 * `source: "sample"` makes every part labelled illustrative.
 */
export async function ActivitySection() {
  const { eyebrow, heading, supportingText } = activitySection;
  const live = await getLiveActivity();
  const { source, calendar, stats, events, repositories } = live ?? engineeringActivity;
  const sample = source === "sample";
  const updatedAt = live?.profileFetchedAt ?? live?.generatedAt ?? null;
  const updated = updatedAt ? new Date(updatedAt) : null;
  const scope = live?.contributionsSource === "profile" ? "My GitHub profile" : "Public repositories shown on this portfolio";
  const githubUrl = profile.socials.find((s) => s.id === "github")?.href ?? null;

  return (
    <SectionWrapper
      id="activity"
      className="lg:flex lg:min-h-[calc(100svh-var(--nav-height))] lg:flex-col lg:justify-center lg:py-[clamp(0.75rem,2.6vh,2rem)]"
      transitionClassName="lg:w-full"
      containerClassName="lg:w-full"
    >
      <Stagger as="header" stagger={0.1} className="lg:grid lg:grid-cols-[minmax(0,1fr)_auto] lg:items-end lg:gap-10">
        <div>
          <StaggerItem variant="left">
            <Eyebrow>{eyebrow}</Eyebrow>
          </StaggerItem>
          <StaggerItem>
            <h2
              id="activity-heading"
              className="mt-5 text-display-lg font-medium text-foreground lg:mt-[clamp(0.5rem,1.4vh,1rem)] lg:whitespace-nowrap lg:text-[clamp(1.625rem,4.2vh,2.75rem)]"
            >
              {heading.lead} <span className="text-gradient-accent">{heading.highlight}</span>
            </h2>
          </StaggerItem>
          <StaggerItem as="p" className="mt-4 max-w-2xl text-lead text-foreground-secondary lg:mt-[clamp(0.25rem,1vh,0.75rem)] lg:text-[clamp(0.85rem,1.7vh,1rem)]">
            {supportingText}
          </StaggerItem>
        </div>
        {sample && (
          <StaggerItem className="mt-5 lg:mt-0 lg:max-w-[17rem]">
            <p className="rounded-xl border border-dashed border-status-pending/40 bg-status-pending/5 px-3.5 py-2.5 text-xs leading-relaxed text-foreground/80">
              <span className="flex items-center gap-2 font-mono text-[0.625rem] uppercase tracking-[0.14em] text-status-pending">
                <span aria-hidden className="size-1.5 rounded-full bg-status-pending" />
                Sample data
              </span>
              <span className="mt-1 block">Illustrative values only — not real GitHub statistics. A live source will be connected later.</span>
              {githubUrl && (
                <a href={githubUrl} target="_blank" rel="noopener noreferrer" className="mt-1.5 inline-flex items-center gap-1 font-medium text-accent-secondary hover:underline">
                  See real activity on GitHub <ArrowUpRight aria-hidden className="size-3" />
                </a>
              )}
            </p>
          </StaggerItem>
        )}
        {!sample && (
          <StaggerItem className="mt-5 lg:mt-0 lg:max-w-[17rem]">
            <p className="rounded-xl border border-border bg-surface/50 px-3.5 py-2.5 text-xs leading-relaxed text-foreground/80">
              <span className="flex items-center gap-2 font-mono text-[0.625rem] uppercase tracking-[0.14em] text-status-active">
                <span aria-hidden className="size-1.5 rounded-full bg-status-active" />
                Live from GitHub
              </span>
              <span className="mt-1 block">
                {live?.privateContributions ? (
                  <>
                    {scope}: {live.publicContributions.toLocaleString("en-GB")} public and{" "}
                    {live.privateContributions.toLocaleString("en-GB")} private contributions. Private work is counted, not
                    shown.
                  </>
                ) : (
                  `${scope}, public contributions only.`
                )}
                {updated && !Number.isNaN(updated.getTime()) && (
                  <>
                    {" "}
                    Updated{" "}
                    {updated.toLocaleString("en-GB", {
                      day: "numeric",
                      month: "short",
                      hour: "2-digit",
                      minute: "2-digit",
                      timeZone: "UTC",
                    })}{" "}
                    UTC.
                  </>
                )}
              </span>
            </p>
          </StaggerItem>
        )}
      </Stagger>

      <Reveal className="mt-8 lg:mt-[clamp(0.75rem,2.6vh,1.75rem)]">
        <EngineeringStats stats={stats} sample={sample} />
      </Reveal>

      <div className="mt-3 grid gap-3 lg:grid-cols-[minmax(0,1.6fr)_minmax(0,1fr)]">
        <div className="flex min-w-0 flex-col gap-3">
          <Reveal delay={0.05}>
            <section aria-labelledby="activity-heatmap" className={panel}>
              <div className="mb-3 flex items-center justify-between">
                <h3 id="activity-heatmap" className={panelLabel}>Contributions · last 12 months</h3>
                {sample && <span className="font-mono text-[0.625rem] uppercase tracking-[0.12em] text-status-pending">sample</span>}
              </div>
              <ContributionHeatmap calendar={calendar} sample={sample} />
            </section>
          </Reveal>
          <Reveal delay={0.1}>
            <section aria-labelledby="activity-repos">
              <h3 id="activity-repos" className={`${panelLabel} mb-2.5 mt-1`}>Selected repositories</h3>
              <RepositoryCards repositories={repositories} sample={sample} />
            </section>
          </Reveal>
        </div>

        <Reveal delay={0.15} className="min-w-0">
          <section aria-labelledby="activity-feed" className={`${panel} h-full`}>
            <div className="mb-2 flex items-center justify-between">
              <h3 id="activity-feed" className={panelLabel}>Recent activity</h3>
              {sample && <span className="font-mono text-[0.625rem] uppercase tracking-[0.12em] text-status-pending">sample</span>}
            </div>
            <ActivityTimeline events={events} sample={sample} />
          </section>
        </Reveal>
      </div>
    </SectionWrapper>
  );
}
