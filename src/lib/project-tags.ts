import { technologies } from "@/data/technologies";
import type { Project, Technology, TechnologyId } from "@/types/content";

const registry: Record<TechnologyId, Technology> = technologies;

export interface ProjectTag {
  label: string;
  /** `true` = confirmed technology (solid chip); `false` = key concept (dashed chip). */
  tech: boolean;
}

/**
 * A project's tags for cards: technologies first, then key concepts, with
 * duplicates removed (case-insensitive) so a concept that names a listed
 * technology — e.g. "Image processing" — appears once, as the technology.
 */
export function projectTags(project: Project, limit = Infinity): ProjectTag[] {
  const seen = new Set<string>();
  const tags: ProjectTag[] = [];
  const add = (label: string, tech: boolean) => {
    const key = label.trim().toLowerCase();
    if (seen.has(key)) return;
    seen.add(key);
    tags.push({ label, tech });
  };
  for (const t of project.technologies) add(registry[t].label, true);
  for (const name of project.detectedStack ?? []) add(name, true);
  for (const c of project.concepts) add(c, false);
  return tags.slice(0, limit);
}
