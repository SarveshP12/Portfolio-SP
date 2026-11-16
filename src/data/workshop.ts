import type { JournalEntry, LearningTopic, WorkshopMilestone, WorkshopProject, WorkshopStatus } from "@/types/content";

/**
 * Currently Building — "the workshop".
 *
 * CONTENT RULES
 * - `status` stays `null` until Sarvesh confirms it. Null renders as
 *   "Status to confirm" — never as active work.
 * - Milestones with `verified: false` and journal entries with
 *   `illustrative: true` are examples and are labelled in the UI.
 *   Replace them with real ones (and flip the flag) as work happens.
 * - Never add progress percentages, results or completion claims.
 */

export const workshopSection = {
  eyebrow: "Currently in the Workshop",
  heading: { lead: "Not Everything Is Finished.", highlight: "That’s the Point." },
  supportingText: "An evolving collection of experiments, ideas and systems currently taking shape.",
};

export const workshopStatusMeta: Record<WorkshopStatus, { label: string; dot: string; text: string }> = {
  exploring: { label: "Exploring", dot: "bg-spec-generative", text: "text-spec-generative-soft" },
  planning: { label: "Planning", dot: "bg-spec-engineering", text: "text-spec-engineering-soft" },
  "in-progress": { label: "In progress", dot: "bg-status-active", text: "text-spec-predictive-soft" },
  "on-hold": { label: "On hold", dot: "bg-status-idle", text: "text-foreground-secondary" },
  completed: { label: "Completed", dot: "bg-accent-secondary", text: "text-accent-secondary" },
};

export const workshopProjects: WorkshopProject[] = [
  {
    id: "turbofan",
    title: "Turbofan Engine Digital Twin",
    summary:
      "A digital-twin-style engine health monitor: multivariate telemetry in, degradation estimates and remaining useful life out.",
    status: "planning",
    specialisation: "predictive",
    focus: ["Remaining Useful Life prediction", "Degradation modelling", "Uncertainty estimation", "Maintenance scenario simulation"],
    nextStep: "Build telemetry ingestion and an RUL baseline.",
    projectSlug: "turbofan-engine-digital-twin",
  },
  {
    id: "repo-intelligence",
    title: "AI-powered Repository Intelligence",
    summary:
      "An idea for helping people understand unfamiliar codebases — summarising structure, surfacing key modules and answering questions about the code.",
    status: null, // PLACEHOLDER — not yet confirmed
    specialisation: "generative",
    focus: ["Code structure mapping", "Repository summarisation", "Semantic code search"],
    nextStep: null,
    projectSlug: null,
  },
  {
    id: "cv-experiments",
    title: "Computer Vision Experiments",
    summary: "Small, focused experiments in detection, classification and image understanding — trying ideas quickly and keeping what holds up.",
    status: "in-progress",
    specialisation: "vision",
    focus: ["Object detection", "Image classification", "Evaluation beyond the benchmark"],
    nextStep: "Compare CNN architectures and their evaluation metrics.",
    projectSlug: "computer-vision-projects",
  },
  {
    id: "rag-systems",
    title: "RAG & Intelligent Knowledge Systems",
    summary:
      "Grounding language models in real documents so answers stay traceable — retrieval quality, chunking and evaluation over the generation itself.",
    status: "in-progress",
    specialisation: "generative",
    focus: ["Retrieval quality", "Chunking strategies", "Answer grounding & evaluation"],
    nextStep: "Improve document ingestion and semantic retrieval.",
    projectSlug: null,
  },
];

/** "Currently Exploring". Context marks topics covered by MSc modules (see data/education.ts). */
export const learningTopics: LearningTopic[] = [
  { id: "deep-learning", label: "Advanced deep learning", context: null },
  { id: "computer-vision", label: "Computer vision", context: "MSc module" },
  { id: "predictive", label: "Predictive modelling", context: "MSc module" },
  { id: "data-intensive", label: "Data-intensive AI", context: "MSc module" },
  { id: "neural-computation", label: "Neural computation", context: "MSc module" },
  { id: "ai-systems", label: "AI systems engineering", context: null },
];

/** Real development activity, oldest first. Add new milestones at the end. */
export const workshopMilestones: WorkshopMilestone[] = [
  {
    id: "solarxchange-architecture",
    title: "Architecture & literature review",
    project: "SolarXchange",
    when: "2025",
    description: "Designed the blockchain-based trading and carbon-credit architecture, informed by a review of 23 research papers.",
    status: "reached",
    verified: true,
  },
  {
    id: "edge-detection",
    title: "Classical edge-detection experiments",
    project: "Computer Vision",
    when: "2025",
    description: "Compared Sobel, Roberts, Prewitt, Laplacian and Canny edge detectors.",
    status: "reached",
    verified: true,
  },
  {
    id: "yolo-ball",
    title: "YOLOv8 ball detector",
    project: "Computer Vision",
    when: "2025 – 2026",
    description: "Trained a YOLOv8 ball-detection model on approximately 5,000 images.",
    status: "reached",
    verified: true,
  },
  {
    id: "trektrail-ci",
    title: "CI & code-quality pipeline",
    project: "TrekTrail",
    when: "2026",
    description: "Set up GitHub Actions with Ruff, isort and Black, and fixed linting and CI issues.",
    status: "reached",
    verified: true,
  },
  {
    id: "ipal-rag",
    title: "RAG pipeline development & debugging",
    project: "iPaL",
    when: "2026",
    description: "Worked on the retrieval architecture and Qdrant integration; investigated Gemini API quota errors.",
    status: "reached",
    verified: true,
  },
  {
    id: "turbofan-baseline",
    title: "Telemetry ingestion & RUL baseline",
    project: "Turbofan Engine Digital Twin",
    when: null,
    description: "Next: ingest engine telemetry and build a first remaining-useful-life baseline.",
    status: "next",
    verified: true,
  },
];

/** Examples until real journal entries are written. */
export const journalEntries: JournalEntry[] = [
  {
    id: "j1",
    date: null,
    title: "Example entry — what a journal note looks like",
    explored: "A short note on the question or experiment of the week.",
    learned: "The one takeaway worth remembering — a result, a dead end, or a better question.",
    project: "Turbofan Engine Digital Twin",
    technology: "Python",
    illustrative: true,
  },
  {
    id: "j2",
    date: null,
    title: "Example entry — a dead end, written down",
    explored: "An approach that looked promising, and the moment it stopped working.",
    learned: "Why it failed, and what that rules out for next time.",
    project: "RAG & Intelligent Knowledge Systems",
    technology: "Embeddings",
    illustrative: true,
  },
  {
    id: "j3",
    date: null,
    title: "Example entry — reading into practice",
    explored: "A paper or lecture idea, tried on a small problem.",
    learned: "What changed between the idea on paper and the version that ran.",
    project: "Computer Vision Experiments",
    technology: "PyTorch",
    illustrative: true,
  },
];
