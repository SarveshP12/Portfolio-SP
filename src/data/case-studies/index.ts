import type { CaseStudy } from "@/types/case-study";
import type { Project } from "@/types/content";
import { getAdjacentProjects, getProjectBySlug } from "@/data/projects";
import { FIXTURE_SLUG, fixtureCaseStudy, fixtureProject } from "./fixture";
import { computerVisionCaseStudy } from "./computer-vision";
import { ipalCaseStudy } from "./ipal";
import { solarxchangeCaseStudy } from "./solarxchange";
import { trektrailCaseStudy } from "./trektrail";
import { turbofanCaseStudy } from "./turbofan";

/**
 * Case studies keyed by project slug. A project without an entry still gets
 * a page — it just shows the basics and a "Documentation status" list.
 * To add one: create `<slug>.ts` exporting a `CaseStudy` and register it here.
 */
const caseStudies: Record<string, CaseStudy> = {
  [ipalCaseStudy.slug]: ipalCaseStudy,
  [turbofanCaseStudy.slug]: turbofanCaseStudy,
  [solarxchangeCaseStudy.slug]: solarxchangeCaseStudy,
  [computerVisionCaseStudy.slug]: computerVisionCaseStudy,
  [trektrailCaseStudy.slug]: trektrailCaseStudy,
};

const isDev = process.env.NODE_ENV === "development";

/** Resolves a project + its case study. The fixture exists only in `next dev`. */
export function getCaseStudyPage(slug: string): { project: Project; caseStudy: CaseStudy | null; fixture: boolean } | null {
  if (slug === FIXTURE_SLUG) {
    return isDev ? { project: fixtureProject, caseStudy: fixtureCaseStudy, fixture: true } : null;
  }
  const project = getProjectBySlug(slug);
  if (!project) return null;
  return { project, caseStudy: caseStudies[slug] ?? null, fixture: false };
}

export function getCaseStudyNeighbours(slug: string) {
  if (slug === FIXTURE_SLUG) return { previous: null, next: null };
  return getAdjacentProjects(slug);
}
