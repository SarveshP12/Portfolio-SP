import type { NavItem } from "@/types/content";

/** Primary navigation. `id` matches the homepage section id. */
export const primaryNav: NavItem[] = [
  { id: "home", label: "Home", href: "/#home" },
  { id: "about", label: "About", href: "/#about" },
  { id: "education", label: "Education", href: "/#education" },
  { id: "expertise", label: "Expertise", href: "/#expertise" },
  { id: "projects", label: "Projects", href: "/#projects" },
  { id: "research", label: "Research", href: "/#research" },
  { id: "writing", label: "Writing", href: "/#writing" },
  { id: "contact", label: "Contact", href: "/#contact" },
];

/** Active nav item for routes other than the homepage (prefix match). */
export const routeNavMap: { prefix: string; id: string }[] = [
  { prefix: "/projects", id: "projects" },
  { prefix: "/articles", id: "writing" },
];

/**
 * Homepage sections without their own nav item, mapped to the item they belong
 * to. An empty string clears the highlight (the section belongs to no item).
 */
export const sectionNavAliases: Record<string, string> = {
  "research-interests": "research",
  activity: "",
  building: "",
};
