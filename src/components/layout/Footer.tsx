import { Mail } from "lucide-react";
import Link from "next/link";
import type { ComponentType, SVGProps } from "react";
import { primaryNav } from "@/data/navigation";
import { profile } from "@/data/profile";
import { GitHubIcon, LinkedInIcon } from "@/components/ui/BrandIcons";
import { Container } from "@/components/ui/Container";
import type { SocialId } from "@/types/content";

const socialIcons: Record<SocialId, ComponentType<SVGProps<SVGSVGElement>>> = {
  linkedin: LinkedInIcon,
  github: GitHubIcon,
  email: Mail,
};

const links = [
  ...primaryNav.map((n) => ({ href: n.href, label: n.label })),
  { href: "/projects", label: "All projects" },
  { href: "/articles", label: "Writing archive" },
];

/**
 * Site footer. Compact: on desktop its height is fixed by --footer-height so
 * the homepage's Contact section + footer share exactly one screen.
 * Social icons come from data/profile.ts; unset ones are shown muted and
 * are not links.
 */
export function Footer() {
  const year = new Date().getFullYear();

  return (
    <footer className="relative border-t border-border/60 lg:flex lg:h-[var(--footer-height)] lg:flex-col lg:justify-center">
      <Container className="py-10 lg:py-0">
        <div className="grid gap-8 lg:grid-cols-[auto_minmax(0,1fr)_auto] lg:items-center lg:gap-12">
          <div>
            <Link href="/#home" aria-label="SARVESH.OS — home" className="font-display text-[1.0625rem] font-semibold tracking-[0.08em] text-foreground">
              SARVESH<span className="text-accent">.</span>
              <span className="text-accent-secondary">OS</span>
            </Link>
            <p className="mt-1.5 max-w-[17rem] text-xs leading-relaxed text-foreground-secondary">{profile.tagline}</p>
          </div>

          <nav aria-label="Footer">
            <ul className="flex flex-wrap gap-x-5 gap-y-2 text-[0.8125rem] lg:justify-center">
              {links.map((l) => (
                <li key={l.href}>
                  <Link href={l.href} className="text-foreground-secondary transition-colors hover:text-foreground">
                    {l.label}
                  </Link>
                </li>
              ))}
            </ul>
          </nav>

          <ul className="flex items-center gap-2" aria-label="Profiles">
            {profile.socials.map((s) => {
              const Icon = socialIcons[s.id];
              if (!s.href) {
                return (
                  <li key={s.id}>
                    <span
                      title={`${s.label} — not added yet`}
                      className="grid size-9 cursor-not-allowed place-items-center rounded-full border border-dashed border-border text-foreground-secondary/40"
                    >
                      <Icon aria-hidden className="size-3.5" />
                      <span className="sr-only">{s.label} (not added yet)</span>
                    </span>
                  </li>
                );
              }
              const isMail = s.href.startsWith("mailto:");
              return (
                <li key={s.id}>
                  <a
                    href={s.href}
                    {...(isMail ? {} : { target: "_blank", rel: "noopener noreferrer" })}
                    className="grid size-9 place-items-center rounded-full border border-border text-foreground-secondary transition-colors hover:border-accent/70 hover:text-foreground"
                  >
                    <Icon aria-hidden className="size-3.5" />
                    <span className="sr-only">{s.label}</span>
                  </a>
                </li>
              );
            })}
          </ul>
        </div>

        <div className="mt-8 flex flex-col gap-2 border-t border-border/70 pt-4 font-mono text-[0.6875rem] text-foreground-secondary sm:flex-row sm:items-center sm:justify-between lg:mt-5">
          <p>
            © {year} {profile.name}. All rights reserved.
          </p>
          <p>
            {profile.role} · {profile.location}
          </p>
        </div>
      </Container>
    </footer>
  );
}
