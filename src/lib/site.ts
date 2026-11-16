import { profile } from "@/data/profile";

export const siteConfig = {
  name: profile.wordmark,
  title: `${profile.name} — ${profile.role}`,
  description: `${profile.name}, ${profile.role}. ${profile.tagline} ${profile.affiliation.degree}, ${profile.affiliation.institution}.`,
  locale: "en_GB",
  /** Mirrors --background in globals.css (metadata cannot read CSS variables). */
  themeColor: "#101116",
} as const;
