/**
 * Content models for SARVESH PATIL.
 *
 * UI components only consume these types; the data itself lives in
 * `src/data/*`. Keeping this boundary means a later CMS, database or
 * integration can supply the same shapes without UI changes.
 *
 * Convention: unknown values are `null` (never invented), and entries that
 * exist only to show layout are flagged `isPlaceholder: true`.
 */

import type { TechIconId } from "@/lib/tech-icons";

export type SpecialisationId = "vision" | "predictive" | "generative" | "engineering";

export interface Specialisation {
  id: SpecialisationId;
  title: string;
  shortTitle: string;
  description: string;
  /** One-word field of focus, shown as card metadata (e.g. "Perception"). */
  focus: string;
  /** Technology ids from `src/data/technologies.ts`, in display order. */
  technologies: TechnologyId[];
}

/* ── Technologies & the knowledge graph ── */

/**
 * What kind of thing a technology is. Drives graph node styling and the
 * grouping legend; it is a classification, not a proficiency level.
 */
export type TechnologyKind = "language" | "framework" | "library" | "platform" | "method";

export interface Technology {
  label: string;
  /** Compact label for dense views such as the knowledge graph. */
  short?: string;
  kind: TechnologyKind;
  /** Optional brand mark for the icon set in `src/lib/tech-icons.ts`. */
  icon?: TechIconId;
}

/** Registry key — see `src/data/technologies.ts`. */
export type TechnologyId = keyof typeof import("@/data/technologies").technologies;

export interface TechCategory {
  id: string;
  title: string;
  description: string;
  technologies: TechnologyId[];
  /** Shown when the list is empty or still being confirmed. Never filled with guesses. */
  pendingNote?: string;
}

export type GraphNodeType = "specialisation" | "project" | TechnologyKind;

export interface GraphNode {
  id: string;
  label: string;
  type: GraphNodeType;
  /** Owning specialisation (colour), when there is exactly one. */
  specialisation: SpecialisationId | null;
  /** Placeholder project — drawn dashed and labelled as such. */
  placeholder?: boolean;
}

export interface GraphEdge {
  source: string;
  target: string;
  /** How the link was established — every edge is curated, none are inferred from repositories. */
  relation: "uses" | "belongs-to";
}

export type SocialId = "linkedin" | "github" | "email";

export interface SocialLink {
  id: SocialId;
  label: string;
  /** `null` = not configured yet; the UI hides or disables the link. */
  href: string | null;
}

export interface Profile {
  name: string;
  role: string;
  wordmark: string;
  tagline: string;
  /** Short hero introduction under the name and role. */
  intro: string;
  summary: string;
  portrait: ImageAsset | null;
  /** Tools shown in the hero strip, in display order. */
  heroStack: { id: TechIconId; label: string }[];
  location: string;
  affiliation: { degree: string; institution: string; country: string };
  /** Path to a CV inside `/public`, e.g. "/cv/sarvesh-patil-cv.pdf". */
  cvPath: string | null;
  socials: SocialLink[];
  /** Phone numbers shown in the Contact section. Remove an entry to unpublish it. */
  phones: { label: string; number: string }[];
}

export interface ImageAsset {
  src: string;
  alt: string;
  width: number;
  height: number;
}

export interface CampusImage extends ImageAsset {
  /** Where the image focuses when cropped (CSS object-position). */
  focus?: string;
  /** Attribution for licensed photography. */
  credit: { author: string; license: string; sourceUrl: string } | null;
}

export type EducationHighlightIcon = "grade" | "focus" | "work" | "status";

export interface EducationEntry {
  id: string;
  /** Selector label, e.g. "NMIMS University". */
  shortName: string;
  institution: string;
  /** Optional full legal name shown under the institution. */
  institutionFull: string | null;
  location: string;
  /** Rendered "<award> in <field>" with the award highlighted. */
  award: string;
  field: string;
  /** Full qualification title, used in the selector. */
  qualification: string;
  period: string | null;
  status: "completed" | "in-progress";
  summary: string;
  /** Authentic campus photography only — `null` shows an "add photo" state. */
  image: CampusImage | null;
  /** `value: null` renders `pendingText` (default "To be confirmed") — never a guessed figure. */
  highlights: { label: string; value: string | null; icon: EducationHighlightIcon; pendingText?: string }[];
  /** Chip list, e.g. core subjects / modules. */
  subjects: { title: string; items: string[] };
  /** Glass card over the campus photo, e.g. involvement / current focus. */
  feature: { title: string; items: string[] };
}

export interface EducationSectionContent {
  eyebrow: string;
  heading: { lead: string; highlight: string };
  supportingText: string;
}

/** Only set when verified. `null` renders nothing — never a guessed status. */
export type ProjectStatus = "concept" | "in-progress" | "completed";

/** Generated illustration shown until a real project image is supplied. */
export type ProjectVisual = "turbofan" | "energy" | "retrieval" | "trail" | "learning" | "vision" | "repository";

export interface Project {
  id: string;
  /** Unique URL segment for /projects/[slug]. */
  slug: string;
  title: string;
  /** Display category, e.g. "Predictive Maintenance / Applied AI". */
  category: string;
  /** Specialisation the project sits under — drives colour, filters and the knowledge graph. */
  specialisation: SpecialisationId;
  /** One or two sentences for cards. */
  description: string;
  /** Longer case-study introduction. `null` until written (PLACEHOLDER). */
  overview: string | null;
  /** Ideas and techniques the project explores, as stated by Sarvesh. */
  concepts: string[];
  /** Verified technologies only — ids from `src/data/technologies.ts`. */
  technologies: TechnologyId[];
  /** Real screenshot or photo. `null` shows the generated `visual` instead. */
  image: ImageAsset | null;
  visual: ProjectVisual;
  status: ProjectStatus | null;
  /** Verified recognition, e.g. a research acceptance. */
  recognition: { label: string; detail: string | null; href: string | null } | null;
  githubUrl: string | null;
  liveDemoUrl: string | null;
  featured: boolean;
  year: string | null;
  /**
   * Set for projects that come from a GitHub repository selected in /admin and
   * have no case study: cards link here (the repository) instead of /projects/[slug].
   */
  externalUrl?: string | null;
  /** Technology names detected from the repository's own files (GitHub-sourced projects). */
  detectedStack?: string[];
  /* Detailed case study lives in src/data/case-studies (optional, keyed by slug). */
}

export type ExperienceKind = "work" | "leadership";

/**
 * One timeline entry. Convention as elsewhere: unknown = `null` / empty array,
 * rendered as an explicit placeholder — never guessed.
 */
export interface ExperienceEntry {
  id: string;
  kind: ExperienceKind;
  /** Exact confirmed role title. `null` shows `area` with a "title to be confirmed" note. */
  role: string | null;
  /** Field of work, e.g. "Software Engineering" — used when `role` is not confirmed. */
  area: string | null;
  organisation: string;
  /** Secondary organisation line, e.g. "NMIMS University". */
  organisationDetail: string | null;
  period: string | null;
  location: string | null;
  /** Client organisation, for consultancy work. */
  client: string | null;
  /** Projects contributed to. `slug` links to a case study when one exists. */
  projects: { label: string; slug: string | null }[];
  /** Short, carefully worded overview (no ownership or impact claims). */
  summary: string | null;
  /** Verified responsibilities only. Empty → placeholder. */
  responsibilities: string[];
  /** Areas of work. */
  focus: string[];
  technologies: TechnologyId[];
  /** Skills developed — only when confirmed. */
  skills: string[];
}

export type PublicationStatus = "published" | "accepted" | "preprint" | "in-progress";

/** A paper Sarvesh authored or co-authored. Never use this for external papers. */
export interface Publication {
  id: string;
  title: string;
  /** Exactly as listed by the publisher — never inferred. */
  authors: string[];
  /** The author name that refers to Sarvesh, highlighted in the list. */
  self: string;
  /** Short venue label, e.g. "AIST 2025". */
  venue: string | null;
  /** Full conference / journal name, once verified. `null` → placeholder. */
  venueFull: string | null;
  publisher: string | null;
  year: string | null;
  /** Human-readable publication date, once verified. `null` → placeholder. */
  publishedOn: string | null;
  pages: string | null;
  status: PublicationStatus;
  abstract: string | null;
  /** What the paper contributes, stated from the paper itself. */
  contributions: string[];
  /** Headline results reported in the paper (baseline → proposed). */
  results: { metric: string; baseline: string | null; proposed: string; note?: string }[];
  keywords: string[];
  /** Publisher landing page, once verified. */
  href: string | null;
  /** Verified DOI (without the https://doi.org/ prefix). */
  doi: string | null;
  /** Openly accessible PDF, if one exists. */
  pdfUrl: string | null;
}

/** A standing research interest — a field of focus, not an achievement. */
export interface ResearchInterest {
  id: string;
  title: string;
  description: string;
  specialisation: SpecialisationId;
  topics: string[];
}

export type ArticlePlatform = "linkedin" | "medium";

export type ArticleCategory = "ai" | "ml" | "cv" | "software" | "research" | "personal";

/**
 * A piece of writing published elsewhere (LinkedIn / Medium). Shaped so a
 * future sync job can map platform data onto it 1:1 — no field is UI-only.
 */
export interface Article {
  id: string;
  slug: string;
  title: string;
  excerpt: string;
  platform: ArticlePlatform;
  /** ISO date string. `null` while a draft. */
  publishedAt: string | null;
  /** Path under /public or an absolute URL. `null` → generated cover. */
  coverImage: { src: string; alt: string } | null;
  category: ArticleCategory;
  tags: string[];
  /** Minutes. `null` when the platform doesn't give one (e.g. LinkedIn posts). */
  readingTime: number | null;
  /** Original post / article. `null` while a draft — the card is then not a link. */
  externalUrl: string | null;
  featured: boolean;
  /**
   * "draft" = placeholder for writing not yet published. Drafts are clearly
   * labelled, never linked, and hidden as soon as any real article exists.
   */
  status: "published" | "draft";
}

/* ── Engineering activity ─────────────────────────────────────────────
 * Shaped to match what GitHub's contribution calendar, events and repo
 * endpoints return, so a later sync can fill these without UI changes.
 * `source: "sample"` data must always be labelled as illustrative.
 */

export type ActivityDataSource = "sample" | "github";

export interface ContributionDay {
  /** ISO date (YYYY-MM-DD). */
  date: string;
  /** All contributions that day (public + private). */
  count: number;
  /** Anonymous private share of `count`; absent when private contributions are not included. */
  private?: number;
}

/** Weeks run Sunday → Saturday, oldest first (GitHub's layout). */
export interface ContributionCalendar {
  weeks: ContributionDay[][];
  total: number;
  /** Private share of `total`, present only when the per-day split is exact. */
  private?: number;
}

export type EngineeringStatId = "contributions" | "repositories" | "pullRequests" | "issues" | "stars";

export interface EngineeringStat {
  id: EngineeringStatId;
  label: string;
  /** `null` → neutral placeholder ("—"). */
  value: number | null;
  /** Short context, e.g. "last 12 months". */
  caption: string;
}

export type ActivityEventType = "commit" | "pull-request" | "issue" | "repository" | "release" | "milestone";

export interface ActivityEvent {
  id: string;
  type: ActivityEventType;
  repository: string;
  description: string;
  /** ISO date. */
  date: string;
  href: string | null;
}

export interface RepositorySummary {
  name: string;
  description: string;
  language: string | null;
  stars: number | null;
  /** ISO date. */
  updatedAt: string | null;
  url: string | null;
}

export interface EngineeringActivity {
  source: ActivityDataSource;
  calendar: ContributionCalendar;
  stats: EngineeringStat[];
  events: ActivityEvent[];
  repositories: RepositorySummary[];
}

/* ── Workshop (Currently Building) ─────────────────────────────────
 * Hand-maintained for now; shaped so verified development activity can
 * update it later. `status: null` means "not confirmed" and is shown as such.
 */

export type WorkshopStatus = "exploring" | "planning" | "in-progress" | "on-hold" | "completed";

export interface WorkshopProject {
  id: string;
  title: string;
  summary: string;
  /** `null` → not confirmed; rendered as "Status to confirm". */
  status: WorkshopStatus | null;
  specialisation: SpecialisationId;
  /** Areas being looked at — ideas, not achievements. */
  focus: string[];
  /** Confirmed next step only. */
  nextStep: string | null;
  /** Case study slug under /projects, when one exists. */
  projectSlug: string | null;
}

export interface LearningTopic {
  id: string;
  label: string;
  /** Where the learning happens, e.g. "MSc module". `null` = self-directed. */
  context: string | null;
}

export interface WorkshopMilestone {
  id: string;
  title: string;
  project: string;
  /** Free-text period, e.g. "2025" or "Jan 2026". `null` when not dated. */
  when: string | null;
  description: string;
  status: "reached" | "next" | "planned";
  /** `false` → illustrative example, labelled in the UI. */
  verified: boolean;
}

export interface JournalEntry {
  id: string;
  /** ISO date, or `null` for undated examples. */
  date: string | null;
  title: string;
  explored: string;
  learned: string;
  project: string | null;
  technology: string | null;
  /** `true` → sample entry, labelled in the UI. */
  illustrative: boolean;
}

export type AboutTagIcon = "applied" | "vision" | "distributed" | "predictive" | "systems";
export type AboutFactIcon = "education" | "background" | "from" | "based";

export interface AboutContent {
  eyebrow: string;
  /** Heading reads `${greeting} ${profile.name}` with the name highlighted. */
  greeting: string;
  intro: string;
  /** Short, personal line shown under the intro. */
  outro?: string;
  focusTags: { label: string; icon: AboutTagIcon }[];
  achievementsTitle: string;
  /** `title` renders bold; `detail` follows it (include any leading "—"). */
  achievements: { title: string; detail: string }[];
  facts: { label: string; icon: AboutFactIcon; lines: string[] }[];
  focusAreasTitle: string;
  /** Areas of interest — deliberately unranked (no proficiency levels). */
  focusAreas: string[];
}

export interface NavItem {
  id: string;
  label: string;
  href: string;
}
