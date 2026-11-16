import type { Project } from "@/types/content";
import { cn } from "@/lib/utils";
import { Stagger, StaggerItem } from "@/components/effects/Stagger";
import { PlaceholderNote } from "@/components/ui/PlaceholderNote";
import { showcaseSlots } from "@/lib/project-layout";
import { ProjectCard } from "./ProjectCard";

export function ProjectGrid({
  projects,
  headingLevel,
  layout = "showcase",
}: {
  projects: Project[];
  headingLevel?: "h2" | "h3";
  /** `showcase` = editorial mix of sizes; `list` = even grid for browsing. */
  layout?: "showcase" | "list";
}) {
  if (projects.length === 0) {
    return <PlaceholderNote title="Projects coming soon">Case studies will be published here.</PlaceholderNote>;
  }

  const slots = layout === "showcase" ? showcaseSlots(projects.length) : null;

  return (
    <Stagger
      as="ul"
      stagger={0.1}
      className={cn("grid gap-4 lg:gap-5", layout === "showcase" ? "md:grid-cols-2 lg:grid-cols-12" : "md:grid-cols-2 lg:grid-cols-3")}
    >
      {projects.map((project, i) => {
        const slot = slots?.[i];
        return (
          <StaggerItem
            as="li"
            variant="scale"
            key={project.slug}
            className={cn(slot?.variant === "spotlight" && "md:col-span-2", slot?.span)}
          >
            <ProjectCard project={project} index={i + 1} variant={slot?.variant ?? "standard"} headingLevel={headingLevel} />
          </StaggerItem>
        );
      })}
    </Stagger>
  );
}
