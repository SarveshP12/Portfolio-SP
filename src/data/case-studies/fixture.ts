import type { CaseStudy } from "@/types/case-study";
import type { Project } from "@/types/content";

/**
 * DEVELOPMENT-ONLY TEMPLATE FIXTURE.
 *
 * Fills every optional section so the case-study template can be checked
 * end to end. Served at /projects/template-fixture in `next dev` only —
 * never listed, never statically generated, 404 in production.
 * All content is invented test data and is labelled "Fixture" in the UI.
 */

export const FIXTURE_SLUG = "template-fixture";

export const fixtureProject: Project = {
  id: "template-fixture",
  slug: FIXTURE_SLUG,
  title: "Template Fixture",
  category: "Development only · Test data",
  specialisation: "engineering",
  description: "A fake project that exercises every section of the case-study template. Not real work.",
  overview: null,
  concepts: ["Fixture", "Template test"],
  technologies: ["python", "fastapi", "docker", "qdrant"],
  image: null,
  visual: "retrieval",
  status: "in-progress",
  recognition: null,
  githubUrl: "https://example.com/fixture-repo",
  liveDemoUrl: null,
  featured: false,
  year: "2026",
};

export const fixtureCaseStudy: CaseStudy = {
  slug: FIXTURE_SLUG,
  overview: {
    problem: "Fixture problem statement — checks that a long paragraph wraps and reads well in the overview column.",
    motivation: "Fixture motivation — ensures optional overview fields render independently.",
    objectives: ["Fixture objective one", "Fixture objective two", "Fixture objective three"],
    solution: "Fixture solution — a short description of the proposed approach.",
    features: [
      { title: "Fixture feature A", description: "Checks feature cards." },
      { title: "Fixture feature B", description: "Checks a second card in the grid." },
      { title: "Fixture feature C", description: "Checks wrapping to a new row." },
    ],
    audience: "Fixture audience — developers checking the template.",
  },
  implementation: [
    { layer: "architecture", summary: "Fixture architecture summary.", points: ["Fixture point"] },
    { layer: "stack", summary: "Fixture stack summary.", tools: ["Python", "FastAPI", "Docker"] },
    { layer: "frontend", summary: "Fixture frontend summary.", tools: ["Next.js"] },
    { layer: "backend", summary: "Fixture backend summary.", points: ["Fixture point one", "Fixture point two"], tools: ["FastAPI"] },
    { layer: "database", summary: "Fixture database summary.", tools: ["PostgreSQL"] },
    { layer: "ml", summary: "Fixture ML summary.", tools: ["PyTorch"] },
    { layer: "apis", summary: "Fixture API summary." },
    { layer: "deployment", summary: "Fixture deployment summary.", tools: ["Docker"] },
  ],
  architecture: {
    basis: "fixture",
    caption: "Fixture architecture used to test the explorer.",
    nodes: [
      { id: "client", label: "Fixture client", kind: "client", description: "Fixture node.", x: 0, y: 100 },
      { id: "api", label: "Fixture API", kind: "service", description: "Fixture node with details.", details: ["Detail one", "Detail two"], x: 240, y: 100 },
      { id: "db", label: "Fixture DB", kind: "data", description: "Fixture node.", x: 500, y: 0 },
      { id: "model", label: "Fixture model", kind: "model", description: "Fixture node.", x: 500, y: 200 },
      { id: "ext", label: "Fixture external", kind: "external", description: "Fixture node.", x: 760, y: 100 },
    ],
    edges: [
      { id: "a", source: "client", target: "api", label: "request" },
      { id: "b", source: "api", target: "db" },
      { id: "c", source: "api", target: "model", animated: true },
      { id: "d", source: "model", target: "ext", label: "fixture" },
    ],
  },
  database: {
    basis: "fixture",
    engine: "PostgreSQL (fixture)",
    tables: [
      {
        name: "fixture_user",
        description: "Fixture table.",
        fields: [
          { name: "id", type: "uuid", key: "PK" },
          { name: "email", type: "text", key: "UK" },
          { name: "created_at", type: "timestamptz" },
        ],
      },
      {
        name: "fixture_document",
        description: "Fixture table.",
        fields: [
          { name: "id", type: "uuid", key: "PK" },
          { name: "owner_id", type: "uuid", key: "FK", note: "→ fixture_user.id" },
          { name: "title", type: "text" },
          { name: "archived_at", type: "timestamptz", nullable: true },
        ],
      },
    ],
    relations: [{ from: "fixture_user", to: "fixture_document", cardinality: "||--o{", label: "owns" }],
    constraints: ["fixture_document.owner_id references fixture_user.id on delete cascade", "fixture_user.email is unique"],
  },
  workflows: [
    {
      id: "app",
      kind: "application",
      title: "Fixture application flow",
      basis: "fixture",
      mermaid: `flowchart LR
  A[Start] --> B{Fixture check}
  B -- yes --> C[Path one]
  B -- no --> D[Path two]
  C --> E[End]
  D --> E`,
      steps: ["Fixture step one.", "Fixture step two.", "Fixture step three."],
    },
    {
      id: "api",
      kind: "api",
      title: "Fixture API request",
      basis: "fixture",
      mermaid: `sequenceDiagram
  participant C as Client
  participant S as Server
  C->>S: Fixture request
  S-->>C: Fixture response`,
      steps: ["Client sends a fixture request.", "Server replies."],
    },
  ],
  details: {
    basis: "fixture",
    modules: [
      { name: "fixture.api", responsibility: "Fixture HTTP layer.", files: ["api/routes.py", "api/schemas.py"] },
      { name: "fixture.core", responsibility: "Fixture domain logic.", files: ["core/service.py"] },
    ],
    endpoints: [
      { method: "GET", path: "/fixture/items", description: "List fixture items." },
      { method: "POST", path: "/fixture/items", description: "Create a fixture item." },
      { method: "DELETE", path: "/fixture/items/{id}", description: "Delete a fixture item." },
    ],
    dependencies: [
      { name: "fastapi", purpose: "Fixture dependency." },
      { name: "pydantic", purpose: "Fixture dependency." },
    ],
    tests: [{ name: "test_fixture_api.py", scope: "Fixture endpoint tests." }],
  },
  progress: [
    { name: "Fixture completed feature", description: "Checks the completed state.", status: "completed", evidence: { label: "Fixture PR #1", href: "https://example.com" }, updatedAt: "2026-11-01" },
    { name: "Fixture in-progress feature", description: "Checks the in-progress state.", status: "in-progress", updatedAt: "2026-11-10" },
    { name: "Fixture planned feature", description: "Checks the planned state.", status: "planned" },
    { name: "Fixture blocked feature", description: "Checks the blocked state.", status: "blocked", evidence: { label: "Fixture note" } },
    { name: "Fixture unverified feature", description: "Checks the unable-to-verify state.", status: "unverified" },
  ],
  decisions: [
    {
      title: "Fixture decision",
      context: "Fixture context paragraph.",
      alternatives: ["Fixture alternative A", "Fixture alternative B"],
      choice: "Fixture selected approach.",
      reasoning: "Fixture reasoning.",
      tradeoffs: ["Fixture trade-off one", "Fixture trade-off two"],
    },
  ],
  evaluation: {
    basis: "fixture",
    context: "FIXTURE — invented numbers to test layout. Not a real model or dataset.",
    metrics: [
      { name: "Accuracy", value: "0.00 (fixture)" },
      { name: "Precision", value: "0.00 (fixture)" },
      { name: "Recall", value: "0.00 (fixture)" },
      { name: "F1-score", value: "0.00 (fixture)" },
    ],
    confusionMatrix: { labels: ["Class A", "Class B", "Class C"], values: [[40, 6, 4], [5, 38, 7], [3, 8, 39]] },
    curves: [
      {
        kind: "roc",
        title: "ROC (fixture)",
        xLabel: "False positive rate",
        yLabel: "True positive rate",
        series: [{ name: "Fixture", points: [{ x: 0, y: 0 }, { x: 0.1, y: 0.55 }, { x: 0.25, y: 0.78 }, { x: 0.5, y: 0.9 }, { x: 1, y: 1 }] }],
        summary: "Fixture curve",
      },
      {
        kind: "loss",
        title: "Loss (fixture)",
        xLabel: "Epoch",
        yLabel: "Loss",
        series: [
          { name: "Train", points: [{ x: 1, y: 1.2 }, { x: 2, y: 0.8 }, { x: 3, y: 0.6 }, { x: 4, y: 0.5 }, { x: 5, y: 0.45 }] },
          { name: "Validation", points: [{ x: 1, y: 1.3 }, { x: 2, y: 0.95 }, { x: 3, y: 0.8 }, { x: 4, y: 0.76 }, { x: 5, y: 0.78 }] },
        ],
      },
    ],
    latency: { value: "0 ms (fixture)", hardware: "Fixture hardware" },
  },
  assistant: { suggestedQuestions: ["What is this fixture for?", "How is the API structured?", "What are the trade-offs?"] },
  links: [{ label: "Fixture documentation", href: "https://example.com" }],
};
