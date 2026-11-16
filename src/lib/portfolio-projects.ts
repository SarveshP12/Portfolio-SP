/**
 * Projects for the homepage showcase.
 *
 * When repositories have been selected in /admin, the showcase lists exactly
 * those, in the order the backend returns them (most recently pushed first).
 * - A repository that corresponds to a hand-written project (same GitHub URL,
 *   or the same name) keeps that project's case study, text and artwork; the
 *   repository only fills in the GitHub / live links if they were empty.
 * - Any other repository becomes a project built purely from GitHub data
 *   (name, description, detected stack) that links to the repository.
 * When nothing is selected or the backend is unreachable, the hand-written
 * projects are shown as before.
 */
import { projects } from "@/data/projects";
import { getPortfolioRepositories, type PortfolioRepository } from "@/lib/github-repositories";
import type { Project } from "@/types/content";

const CATEGORY_PRIORITY = ["ai_ml", "frontend", "backend", "database", "mobile", "integration"];

const normalise = (s: string) => s.toLowerCase().replace(/[^a-z0-9]/g, "");

export function matchProject(repo: PortfolioRepository): Project | undefined {
  const byUrl = projects.find((p) => p.githubUrl && p.githubUrl.replace(/\/$/, "").toLowerCase() === repo.html_url.toLowerCase());
  if (byUrl) return byUrl;
  const name = normalise(repo.name);
  return projects.find((p) => {
    const keys = [normalise(p.slug), normalise(p.title)].filter((k) => k.length >= 4);
    return keys.some((k) => name === k || name.startsWith(k));
  });
}

function categoryFor(repo: PortfolioRepository): string {
  const names: string[] = [];
  for (const cat of CATEGORY_PRIORITY) {
    for (const t of repo.technologies) {
      if (t.category === cat && !names.includes(t.name)) names.push(t.name);
    }
  }
  if (names.length) return names.slice(0, 2).join(" / ");
  return repo.primary_language ?? "GitHub repository";
}

function fromRepository(repo: PortfolioRepository): Project {
  return {
    id: `github-${repo.id}`,
    slug: `github-${repo.id}`,
    title: repo.name,
    category: categoryFor(repo),
    specialisation: "engineering",
    description: repo.description?.trim() || `${repo.primary_language ?? "Source"} repository on GitHub. No description yet.`,
    overview: null,
    concepts: repo.topics,
    technologies: [],
    detectedStack: repo.technologies.map((t) => t.name),
    image: null,
    visual: "repository",
    status: null,
    recognition: null,
    githubUrl: repo.html_url,
    liveDemoUrl: repo.homepage,
    // With published documentation the project gets its own page; otherwise it links to GitHub.
    externalUrl: repo.has_documentation ? `/projects/repository/${repo.id}` : repo.html_url,
    featured: false,
    year: repo.pushed_at ? String(new Date(repo.pushed_at).getUTCFullYear()) : null,
  };
}

export async function getShowcaseProjects(): Promise<{ projects: Project[]; source: "github" | "static" }> {
  const repos = await getPortfolioRepositories();
  if (repos.length === 0) {
    return { projects: [...projects].sort((a, b) => Number(b.featured) - Number(a.featured)), source: "static" };
  }
  const seen = new Set<string>();
  const list: Project[] = [];
  for (const repo of repos) {
    const match = matchProject(repo);
    const project = match
      ? { ...match, githubUrl: match.githubUrl ?? repo.html_url, liveDemoUrl: match.liveDemoUrl ?? repo.homepage }
      : fromRepository(repo);
    if (seen.has(project.slug)) continue;
    seen.add(project.slug);
    list.push(project);
  }
  return { projects: list, source: "github" };
}

/** The selected repository behind a hand-written project, if any (for its case-study page). */
export async function getRepositoryForProject(project: Project): Promise<PortfolioRepository | null> {
  const repos = await getPortfolioRepositories();
  return repos.find((r) => matchProject(r)?.slug === project.slug) ?? null;
}
