import { ArrowUpRight, FileDown, Mail, Phone } from "lucide-react";
import { Fragment, type ComponentType, type SVGProps } from "react";
import { availability, contactSection, formEndpoint } from "@/data/contact";
import { emailLink, profile } from "@/data/profile";
import { Reveal } from "@/components/effects/Reveal";
import { Stagger, StaggerItem } from "@/components/effects/Stagger";
import { GitHubIcon, LinkedInIcon } from "@/components/ui/BrandIcons";
import { Eyebrow, SectionWrapper } from "@/components/ui/Section";
import { cn } from "@/lib/utils";
import { ContactForm } from "./contact/ContactForm";

type Channel = { id: string; label: string; display: string | null; href: string | null; icon: ComponentType<SVGProps<SVGSVGElement>>; download?: boolean };

const socialHref = (id: "linkedin" | "github") => profile.socials.find((s) => s.id === id)?.href ?? null;
const prettyUrl = (href: string | null) => (href ? href.replace(/^https?:\/\/(www\.)?/, "").replace(/\/$/, "") : null);

/**
 * Closing section. On desktop it shares the final screen with the footer:
 * statement + channels + availability on the left, the form on the right.
 * Every link comes from data/profile.ts; anything unset is shown as "not added yet".
 */
export function ContactSection() {
  const { eyebrow, heading, supportingText } = contactSection;
  const linkedin = socialHref("linkedin");
  const github = socialHref("github");

  const channels: Channel[] = [
    { id: "email", label: "Email", display: emailLink?.href.replace(/^mailto:/, "") ?? null, href: emailLink?.href ?? null, icon: Mail },
    { id: "linkedin", label: "LinkedIn", display: prettyUrl(linkedin), href: linkedin, icon: LinkedInIcon },
    { id: "github", label: "GitHub", display: prettyUrl(github), href: github, icon: GitHubIcon },
    { id: "cv", label: "CV", display: profile.cvPath ? "Download PDF" : null, href: profile.cvPath, icon: FileDown, download: true },
  ];
  const statedAvailability = availability.filter((a) => a.open !== null);

  return (
    <SectionWrapper
      id="contact"
      className="overflow-hidden lg:flex lg:min-h-[calc(100svh-var(--nav-height)-var(--footer-height))] lg:flex-col lg:justify-center lg:py-[clamp(0.75rem,2.4vh,2rem)]"
      transitionClassName="lg:w-full"
      containerClassName="lg:w-full"
    >
      {/* Composed background: soft violet bloom + fine rule grid, fading out */}
      <div aria-hidden className="pointer-events-none absolute inset-0 -z-10">
        <div className="absolute left-[-10%] top-[10%] size-[42rem] rounded-full bg-accent/10 blur-[120px]" />
        <div className="bg-grid absolute inset-0 opacity-[0.18] [mask-image:radial-gradient(60%_60%_at_30%_40%,black,transparent)]" />
      </div>

      <div className="grid gap-12 lg:grid-cols-[minmax(0,1fr)_minmax(0,0.95fr)] lg:items-center lg:gap-[clamp(2rem,4vw,4.5rem)]">
        {/* Statement */}
        <Stagger stagger={0.1}>
          <StaggerItem variant="left">
            <Eyebrow>{eyebrow}</Eyebrow>
          </StaggerItem>
          <StaggerItem>
            <h2
              id="contact-heading"
              className="mt-5 font-display text-[clamp(2.5rem,1.4rem+4.2vw,4.75rem)] font-medium leading-[0.98] tracking-[-0.035em] text-foreground lg:mt-[clamp(0.5rem,1.8vh,1.25rem)] lg:text-[clamp(2.25rem,7vh,4.75rem)]"
            >
              {heading.lead} <span className="text-gradient-accent">{heading.highlight}</span>
            </h2>
          </StaggerItem>
          <StaggerItem as="p" className="mt-5 max-w-lg text-lead text-foreground-secondary lg:mt-[clamp(0.5rem,1.8vh,1.25rem)] lg:text-[clamp(0.875rem,1.9vh,1.125rem)]">
            {supportingText}
          </StaggerItem>

          {/* Channels */}
          <StaggerItem>
            <ul className="mt-8 border-t border-border lg:mt-[clamp(0.75rem,2.6vh,2rem)]">
              {channels.map((c) => {
                const Icon = c.icon;
                const inner = (
                  <>
                    <Icon aria-hidden className="size-4 shrink-0 text-foreground-secondary transition-colors group-hover:text-accent-secondary" />
                    <span className="w-20 shrink-0 font-mono text-[0.6875rem] uppercase tracking-[0.14em] text-foreground-secondary">{c.label}</span>
                    {c.display ? (
                      <span className="min-w-0 flex-1 truncate text-sm text-foreground">{c.display}</span>
                    ) : (
                      <span className="flex-1 text-sm text-foreground-secondary/60">Not added yet</span>
                    )}
                    {c.href && (
                      <ArrowUpRight aria-hidden className="size-4 shrink-0 text-accent-secondary transition-transform group-hover:-translate-y-0.5 group-hover:translate-x-0.5" />
                    )}
                  </>
                );
                const row = "group flex items-center gap-4 border-b border-border py-3 lg:py-[clamp(0.375rem,1.05vh,0.875rem)]";
                return (
                  <Fragment key={c.id}>
                  <li>
                    {c.href ? (
                      <a
                        href={c.href}
                        {...(c.download ? { download: true } : /^(mailto|tel):/.test(c.href) ? {} : { target: "_blank", rel: "noopener noreferrer" })}
                        className={cn(row, "transition-colors hover:bg-surface/40")}
                      >
                        {inner}
                      </a>
                    ) : (
                      <div className={row} aria-label={`${c.label}: not added yet`}>
                        {inner}
                      </div>
                    )}
                  </li>
                  {/* Phone numbers share one row, each its own tap-to-call link */}
                  {c.id === "email" && profile.phones.length > 0 && (
                    <li className={row}>
                      <Phone aria-hidden className="size-4 shrink-0 text-foreground-secondary" />
                      <span className="w-20 shrink-0 font-mono text-[0.6875rem] uppercase tracking-[0.14em] text-foreground-secondary">Phone</span>
                      <span className="flex min-w-0 flex-1 flex-wrap gap-x-4 gap-y-1">
                        {profile.phones.map((p) => (
                          <a
                            key={p.number}
                            href={`tel:${p.number.replace(/\s+/g, "")}`}
                            className="whitespace-nowrap text-sm text-foreground transition-colors hover:text-accent-secondary"
                          >
                            <span className="mr-1.5 font-mono text-[0.625rem] uppercase text-foreground-secondary">{p.label}</span>
                            {p.number}
                          </a>
                        ))}
                      </span>
                    </li>
                  )}
                  </Fragment>
                );
              })}
            </ul>
          </StaggerItem>

          {/* Availability */}
          <StaggerItem>
            <div className="mt-6 lg:mt-[clamp(0.75rem,2.2vh,1.5rem)]">
              <p className="font-mono text-[0.625rem] uppercase tracking-[0.14em] text-foreground-secondary">Availability</p>
              {statedAvailability.length > 0 ? (
                <ul className="mt-2 flex flex-wrap gap-2">
                  {statedAvailability.map((a) => (
                    <li
                      key={a.id}
                      className={cn(
                        "inline-flex items-center gap-2 rounded-full border px-3 py-1 text-xs",
                        a.open ? "border-status-active/40 bg-status-active/10 text-foreground" : "border-border text-foreground-secondary line-through",
                      )}
                    >
                      <span aria-hidden className={cn("relative size-1.5 rounded-full", a.open ? "bg-status-active" : "bg-status-idle")}>
                        {a.open && <span className="absolute inset-0 animate-ping rounded-full bg-status-active/60 [animation-duration:2.2s]" />}
                      </span>
                      {a.label}
                      {!a.open && <span className="sr-only">(not currently)</span>}
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="mt-2 text-xs text-foreground-secondary/70">Not stated yet.</p>
              )}
            </div>
          </StaggerItem>
        </Stagger>

        {/* Form */}
        <Reveal delay={0.15} variant="right">
          <div className="relative rounded-3xl border border-border bg-surface/60 p-6 shadow-[0_30px_80px_-50px_color-mix(in_srgb,var(--accent)_60%,transparent)] backdrop-blur-sm sm:p-8 lg:p-[clamp(1.25rem,3vh,2.25rem)]">
            <span aria-hidden className="absolute inset-x-8 top-0 h-px bg-gradient-to-r from-transparent via-accent-secondary/60 to-transparent" />
            <div className="mb-5 flex items-center justify-between gap-3 lg:mb-[clamp(0.75rem,2vh,1.25rem)]">
              <h3 className="font-display text-lg font-medium text-foreground">Send a message</h3>
              {!formEndpoint && (
                <span className="inline-flex items-center gap-1.5 rounded-full border border-dashed border-status-pending/50 px-2.5 py-0.5 font-mono text-[0.5625rem] uppercase tracking-[0.12em] text-status-pending">
                  <span aria-hidden className="size-1.5 rounded-full bg-status-pending" />
                  Not connected
                </span>
              )}
            </div>
            <ContactForm endpoint={formEndpoint} email={emailLink?.href ?? null} />
          </div>
        </Reveal>
      </div>
    </SectionWrapper>
  );
}
