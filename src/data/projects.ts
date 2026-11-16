import type { Project } from "@/types/content";

/**
 * Projects — the single source of truth for the homepage showcase, the
 * /projects listing, case-study pages and the knowledge graph.
 *
 * CONTENT RULES
 * - Only details Sarvesh has supplied are recorded. Nothing is inferred.
 * - Unknown values stay `null` and render as an explicit placeholder or not
 *   at all: status, year, links, overview, case-study text.
 * - `technologies` lists only tools confirmed for that project (ids from
 *   `technologies.ts`). Ideas and techniques go in `concepts`.
 * - Never add metrics, accuracy, user numbers, deployment or completion claims.
 *
 * EDITABLE PLACEHOLDERS: search this file for `null` to see what's missing.
 */

export const projects: Project[] = [
  {
    id: "turbofan-digital-twin",
    slug: "turbofan-engine-digital-twin",
    title: "Turbofan Engine Digital Twin",
    category: "Predictive Maintenance / Applied AI",
    specialisation: "predictive",
    description:
      "A digital-twin-style aircraft engine health monitoring platform designed to analyse multivariate telemetry, estimate degradation and predict remaining useful life.",
    overview:
      "Aircraft engines generate multivariate telemetry across operating cycles. Maintenance teams need to estimate component degradation and predict remaining useful life before critical failures occur. This project aims to bring RUL forecasting, uncertainty estimation and scenario-based maintenance planning together in one interactive platform.",
    concepts: [
      "Remaining Useful Life prediction",
      "Degradation modelling",
      "Uncertainty estimation",
      "Sensor trend analysis",
      "Maintenance scenario simulation",
    ],
    technologies: [], // Proposed stack not yet confirmed — add tools as they are actually used
    image: null,
    visual: "turbofan",
    status: null,
    recognition: null,
    githubUrl: null, // PLACEHOLDER
    liveDemoUrl: null,
    featured: true,
    year: "2026",
  },
  {
    id: "solarxchange",
    slug: "solarxchange",
    title: "SolarXchange",
    category: "Blockchain / Energy Intelligence",
    specialisation: "engineering",
    description:
      "A peer-to-peer energy trading platform exploring renewable energy transactions and carbon credit tokenisation.",
    overview:
      "Traditional energy systems make it hard for small-scale renewable producers to trade surplus electricity transparently and to show the environmental value of what they generate. SolarXchange explores a peer-to-peer trading architecture with carbon credit tokenisation on Hyperledger Fabric, solar generation estimates from Solcast and NASA POWER, and avoided-emission calculations.",
    concepts: [
      "Peer-to-peer energy trading",
      "Carbon credit tokenisation",
      "Solar generation estimation",
      "Avoided CO₂ emission calculation",
      "Scheduled data processing",
      "Literature review (23 papers)",
    ],
    technologies: ["hyperledgerfabric", "supabase", "solcast", "nasapower"],
    image: null,
    visual: "energy",
    status: null,
    recognition: null, // The AIST 2025 paper is the chaotic cryptography study (see data/research.ts), not this project
    githubUrl: null, // PLACEHOLDER
    liveDemoUrl: null,
    featured: true,
    year: "2025",
  },
  {
    id: "ipal",
    slug: "ipal",
    title: "iPaL",
    category: "LLMs / Retrieval-Augmented Generation",
    specialisation: "generative",
    description:
      "An AI-powered RAG chatbot designed around ICICI Bank policy documents and frequently asked questions.",
    overview:
      "Banking policy documents and FAQs can be hard to navigate. iPaL is a retrieval-augmented assistant that ingests these documents, stores embeddings in Qdrant, retrieves relevant passages through semantic search and generates contextual answers with Google Gemini.",
    concepts: ["Document retrieval", "Semantic search", "Backend API development"],
    technologies: ["python", "gemini", "qdrant", "rag"],
    image: null,
    visual: "retrieval",
    status: "in-progress",
    recognition: null,
    githubUrl: null, // PLACEHOLDER
    liveDemoUrl: null,
    featured: true,
    year: "2026",
  },
  {
    id: "computer-vision",
    slug: "computer-vision-projects",
    title: "Computer Vision Projects",
    category: "Computer Vision / Deep Learning",
    specialisation: "vision",
    description:
      "A collection of visual intelligence experiments involving object detection, image processing and deep learning.",
    overview:
      "Practical computer vision work across detection, classification and classical image analysis: a YOLOv8 ball detector trained on roughly 5,000 images, CNN-based image classification, edge-detection experiments and traditional feature descriptors.",
    concepts: [
      "Object detection with YOLOv8",
      "CNN image classification",
      "Edge detection (Sobel, Roberts, Prewitt, Laplacian, Canny)",
      "Visual feature descriptors",
    ],
    technologies: ["python", "opencv", "yolo", "tensorflow", "cnns", "numpy", "matplotlib", "imageprocessing"],
    image: null,
    visual: "vision",
    status: null,
    recognition: null,
    githubUrl: null, // PLACEHOLDER
    liveDemoUrl: null,
    featured: true,
    year: "2025 – 2026",
  },
  {
    id: "trektrail",
    slug: "trektrail",
    title: "TrekTrail",
    category: "Software Engineering / Backend",
    specialisation: "engineering",
    description:
      "A travel and trekking platform built around a FastAPI backend, PostgreSQL persistence and automated code-quality checks.",
    overview:
      "A platform to organise and manage trekking and travel information through a structured application. The work covers backend development, async database connectivity with PostgreSQL, schema migrations and a CI pipeline that enforces Python code quality.",
    concepts: ["Backend development", "Async database integration", "Schema migrations", "CI & code quality automation"],
    technologies: ["python", "fastapi", "postgresql", "sqlalchemy", "alembic", "asyncpg", "ruff", "isort", "black", "githubactions"],
    image: null,
    visual: "trail",
    status: "in-progress",
    recognition: null,
    githubUrl: null, // PLACEHOLDER
    liveDemoUrl: null,
    featured: false,
    year: "2026",
  },
  {
    id: "shiksha-saathai",
    slug: "shiksha-saathai",
    title: "Shiksha SaathAi",
    category: "Generative AI / Education",
    specialisation: "generative",
    description: "An AI-powered educational assistant concept focused on improving access to learning support.",
    overview:
      "Students need accessible academic support. Shiksha SaathAi is a concept for an AI chatbot that helps learners understand study material through conversation.",
    concepts: ["Educational assistance", "Access to learning support"],
    technologies: [], // Proposed stack not yet confirmed
    image: null,
    visual: "learning",
    status: "concept",
    recognition: null,
    githubUrl: null, // PLACEHOLDER
    liveDemoUrl: null,
    featured: false,
    year: null,
  },
];

export const featuredProjects = projects.filter((p) => p.featured);

export function getProjectBySlug(slug: string): Project | undefined {
  return projects.find((p) => p.slug === slug);
}

/** Previous / next project in display order, for case-study navigation. */
export function getAdjacentProjects(slug: string) {
  const i = projects.findIndex((p) => p.slug === slug);
  return {
    previous: i > 0 ? projects[i - 1] : null,
    next: i >= 0 && i < projects.length - 1 ? projects[i + 1] : null,
  };
}

export const projectStatusLabel = { concept: "Concept", "in-progress": "In progress", completed: "Completed" } as const;
