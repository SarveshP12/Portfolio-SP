import { Mail } from "lucide-react";
import type { ComponentType, SVGProps } from "react";
import { configuredSocials } from "@/data/profile";
import type { SocialId } from "@/types/content";
import { cn } from "@/lib/utils";
import { GitHubIcon, LinkedInIcon } from "./BrandIcons";

const icons: Record<SocialId, ComponentType<SVGProps<SVGSVGElement>>> = {
  linkedin: LinkedInIcon,
  github: GitHubIcon,
  email: Mail,
};

/**
 * Renders only configured links (see src/data/profile.ts). With none set,
 * shows a quiet note instead of dead links.
 */
export function SocialLinks({ className, include }: { className?: string; include?: SocialId[] }) {
  const links = include ? configuredSocials.filter((s) => include.includes(s.id)) : configuredSocials;

  if (links.length === 0) {
    return (
      <p className={cn("font-mono text-xs text-foreground-secondary", className)}>
        Profile links coming soon
      </p>
    );
  }

  return (
    <ul className={cn("flex items-center gap-2", className)}>
      {links.map((link) => {
        const Icon = icons[link.id];
        const isMail = link.href.startsWith("mailto:");
        return (
          <li key={link.id}>
            <a
              href={link.href}
              {...(isMail ? {} : { target: "_blank", rel: "noopener noreferrer" })}
              className="grid size-10 place-items-center rounded-full border border-border text-foreground-secondary transition-colors hover:border-accent/70 hover:text-foreground"
            >
              <Icon className="size-4" />
              <span className="sr-only">{link.label}</span>
            </a>
          </li>
        );
      })}
    </ul>
  );
}
