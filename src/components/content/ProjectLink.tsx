import Link from "next/link";
import type { ComponentPropsWithoutRef } from "react";
import type { Project } from "@/types/content";

/** Where a project card leads: its case study, or its GitHub repository when it has none. */
export function projectDestination(project: Project) {
  if (project.externalUrl?.startsWith("/")) {
    return { href: project.externalUrl, external: false, label: "View documentation" };
  }
  return project.externalUrl
    ? { href: project.externalUrl, external: true, label: "View on GitHub" }
    : { href: `/projects/${project.slug}`, external: false, label: "View case study" };
}

/** Link to a project's destination; external destinations open in a new tab. */
export function ProjectLink({
  project,
  ...rest
}: { project: Project } & Omit<ComponentPropsWithoutRef<"a">, "href">) {
  const dest = projectDestination(project);
  if (dest.external) return <a href={dest.href} target="_blank" rel="noopener noreferrer" {...rest} />;
  return <Link href={dest.href} {...rest} />;
}
