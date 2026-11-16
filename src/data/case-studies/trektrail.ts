import type { CaseStudy } from "@/types/case-study";

/**
 * TrekTrail — case study.
 *
 * Confirmed: FastAPI backend, PostgreSQL via SQLAlchemy + asyncpg, Alembic
 * migrations, and a GitHub Actions CI with Ruff, isort and Black. No route
 * optimisation, recommendations or AI itinerary features are claimed.
 */
export const trektrailCaseStudy: CaseStudy = {
  slug: "trektrail",
  overview: {
    problem: "Create a platform to organise and manage trekking and travel information through a structured application.",
    solution:
      "A FastAPI backend with async PostgreSQL access, versioned schema migrations and a CI pipeline that enforces consistent Python code quality on every change.",
    features: [
      { title: "Backend API", description: "FastAPI services for the platform's data." },
      { title: "Async database access", description: "PostgreSQL through SQLAlchemy and asyncpg." },
      { title: "Schema migrations", description: "Database changes versioned with Alembic." },
      { title: "Automated code quality", description: "Ruff, isort and Black checks in GitHub Actions." },
    ],
  },
  implementation: [
    { layer: "backend", summary: "Python backend built with FastAPI.", tools: ["Python", "FastAPI"] },
    { layer: "database", summary: "PostgreSQL accessed asynchronously, with migrations managed by Alembic.", tools: ["PostgreSQL", "SQLAlchemy", "asyncpg", "Alembic"] },
    { layer: "deployment", summary: "Continuous integration runs linting and formatting checks on every push.", tools: ["GitHub Actions", "Ruff", "isort", "Black"] },
  ],
  workflows: [
    {
      id: "ci",
      kind: "application",
      title: "Code-quality pipeline",
      basis: "conceptual",
      mermaid: `flowchart LR
  A[Push / pull request] --> B[GitHub Actions]
  B --> C[Ruff lint]
  B --> D[isort check]
  B --> E[Black check]
  C & D & E --> F{All pass?}
  F -- yes --> G[Ready to merge]
  F -- no --> H[Fix & push again]`,
      steps: [
        "Every push or pull request triggers a GitHub Actions workflow.",
        "Ruff lints the code, isort checks import order and Black checks formatting.",
        "The change is ready to merge only when all three pass.",
      ],
    },
  ],
  progress: [
    { name: "CI & code-quality checks", description: "GitHub Actions with Ruff, isort and Black.", status: "in-progress" },
    { name: "Database connectivity", description: "PostgreSQL with SQLAlchemy and asyncpg.", status: "unverified" },
    { name: "Backend API", description: "FastAPI endpoints for the platform.", status: "unverified" },
  ],
  assistant: {
    suggestedQuestions: ["How is the database accessed?", "What does the CI pipeline check?", "Why use Alembic?"],
  },
};
