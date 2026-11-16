import type { Specialisation, SpecialisationId } from "@/types/content";

/**
 * The four specialisation areas. Descriptions describe the field of focus,
 * not achievements. `technologies` reference ids in `./technologies.ts`.
 */
export const specialisations: Specialisation[] = [
  {
    id: "vision",
    title: "Computer Vision & Deep Learning",
    shortTitle: "Computer Vision",
    description:
      "Developing intelligent systems that interpret, classify and extract meaningful information from visual data.",
    focus: "Perception",
    technologies: ["python", "opencv", "pytorch", "tensorflow", "yolo", "cnns", "imageprocessing"],
  },
  {
    id: "predictive",
    title: "Predictive Intelligence & Machine Learning",
    shortTitle: "Predictive ML",
    description:
      "Building data-driven models for forecasting, anomaly detection, predictive maintenance and decision support.",
    focus: "Prediction",
    technologies: ["python", "scikitlearn", "pandas", "numpy", "xgboost", "randomforest", "statisticalmodelling"],
  },
  {
    id: "generative",
    title: "LLMs, RAG & Generative AI",
    shortTitle: "Generative AI",
    description:
      "Building intelligent applications that combine language models, retrieval systems and structured knowledge.",
    focus: "Language",
    technologies: ["llmapis", "rag", "qdrant", "embeddings", "fastapi", "promptengineering"],
  },
  {
    id: "engineering",
    title: "Scalable AI Systems & Software Engineering",
    shortTitle: "AI Systems",
    description:
      "Engineering reliable applications and backend systems that make intelligent capabilities usable.",
    focus: "Delivery",
    technologies: [
      "react",
      "nextjs",
      "typescript",
      "nodejs",
      "fastapi",
      "postgresql",
      "supabase",
      "docker",
      "githubactions",
    ],
  },
];

export const specialisationById = Object.fromEntries(
  specialisations.map((s) => [s.id, s]),
) as Record<SpecialisationId, Specialisation>;
