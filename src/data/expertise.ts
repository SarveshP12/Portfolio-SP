import type { TechCategory } from "@/types/content";

/** Technical Expertise section copy. */
export const expertiseSection = {
  eyebrow: "The Engineering Toolkit",
  heading: { lead: "Technology Is the Medium.", highlight: "Intelligence Is the Objective." },
  supportingText:
    "A multidisciplinary toolkit spanning AI research, model development and production-oriented software engineering.",
  categoriesIntro: "Every tool by discipline. Open a category to see what sits inside it.",
  graphDisclaimer: "Relationships are curated by hand, not derived automatically from repositories.",
};

/**
 * Expandable technology categories. Built only from technologies already
 * listed in the profile, specialisations and hero stack. Categories without
 * confirmed tools show `pendingNote` instead of guessed entries.
 */
export const techCategories: TechCategory[] = [
  {
    id: "languages",
    title: "Programming Languages",
    description: "The languages models, services and interfaces are written in.",
    technologies: ["python", "java", "cpp", "r", "sql", "javascript", "typescript"],
  },
  {
    id: "frontend",
    title: "Frontend Engineering",
    description: "Interfaces that make intelligent capabilities usable.",
    technologies: ["react", "nextjs", "html", "css", "tailwindcss", "vite", "typescript"],
  },
  {
    id: "backend",
    title: "Backend Engineering",
    description: "APIs and services that serve models and data.",
    technologies: ["fastapi", "springboot", "springsecurity", "nodejs", "express", "restapis", "llmapis"],
  },
  {
    id: "databases",
    title: "Databases",
    description: "Relational and document storage, ORMs and migrations, and vector search for retrieval.",
    technologies: ["postgresql", "mysql", "mongodb", "supabase", "firebase", "convex", "qdrant", "sqlalchemy", "springdatajpa", "alembic", "asyncpg"],
  },
  {
    id: "cloud",
    title: "Cloud and DevOps",
    description: "Packaging, deploying, automating and keeping code quality consistent.",
    technologies: ["docker", "kubernetes", "aws", "githubactions", "linux", "precommit", "ruff", "black", "isort"],
  },
  {
    id: "dataviz",
    title: "Data Visualisation",
    description: "Communicating data and model behaviour visually.",
    technologies: ["matplotlib", "seaborn"],
  },
  {
    id: "distributed",
    title: "Distributed Computing",
    description: "Running data and AI workloads across machines.",
    technologies: ["kubernetes", "docker", "hyperledgerfabric"],
    pendingNote: "Further distributed data tools to be confirmed.", // PLACEHOLDER
  },
];
