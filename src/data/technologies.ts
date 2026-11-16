import type { Technology } from "@/types/content";

/**
 * Technology registry — the single source of truth for every tool, library,
 * language and method named on the site. Specialisations, categories,
 * projects (`tags`) and the knowledge graph all reference these ids.
 *
 * Only technologies Sarvesh has listed are recorded here. Add new ones here
 * first, then reference them by id.
 */
export const technologies = {
  // Languages
  python: { label: "Python", kind: "language", icon: "python" },
  typescript: { label: "TypeScript", kind: "language" },
  java: { label: "Java", kind: "language" },
  cpp: { label: "C++", kind: "language" },
  r: { label: "R", kind: "language" },
  sql: { label: "SQL", kind: "language" },
  javascript: { label: "JavaScript", kind: "language" },
  html: { label: "HTML", kind: "language" },
  css: { label: "CSS", kind: "language" },

  // Frameworks
  pytorch: { label: "PyTorch", kind: "framework", icon: "pytorch" },
  tensorflow: { label: "TensorFlow", kind: "framework", icon: "tensorflow" },
  react: { label: "React", kind: "framework" },
  nextjs: { label: "Next.js", kind: "framework" },
  nodejs: { label: "Node.js", kind: "framework" },
  fastapi: { label: "FastAPI", kind: "framework" },
  express: { label: "Express", kind: "framework" },
  springboot: { label: "Spring Boot", kind: "framework" },
  springsecurity: { label: "Spring Security", short: "Spring Sec.", kind: "framework" },
  springdatajpa: { label: "Spring Data JPA", short: "Spring JPA", kind: "framework" },
  tailwindcss: { label: "Tailwind CSS", short: "Tailwind", kind: "framework" },
  vite: { label: "Vite", kind: "framework" },

  // Libraries & models
  opencv: { label: "OpenCV", kind: "library" },
  yolo: { label: "YOLOv8", kind: "library" },
  scikitlearn: { label: "Scikit-learn", kind: "library" },
  pandas: { label: "Pandas", kind: "library" },
  numpy: { label: "NumPy", kind: "library" },
  xgboost: { label: "XGBoost", kind: "library" },
  randomforest: { label: "Random Forest", kind: "library" },
  matplotlib: { label: "Matplotlib", kind: "library" },
  seaborn: { label: "Seaborn", kind: "library" },
  sqlalchemy: { label: "SQLAlchemy", kind: "library" },
  alembic: { label: "Alembic", kind: "library" },
  asyncpg: { label: "asyncpg", kind: "library" },
  llmapis: { label: "LLM APIs", kind: "library", icon: "openai" },
  gemini: { label: "Gemini", kind: "library" },

  // Platforms, data stores & infrastructure
  qdrant: { label: "Qdrant", kind: "platform" },
  postgresql: { label: "PostgreSQL", kind: "platform" },
  supabase: { label: "Supabase", kind: "platform" },
  mysql: { label: "MySQL", kind: "platform" },
  mongodb: { label: "MongoDB", kind: "platform" },
  firebase: { label: "Firebase", kind: "platform" },
  convex: { label: "Convex", kind: "platform" },
  solcast: { label: "Solcast API", short: "Solcast", kind: "platform" },
  nasapower: { label: "NASA POWER API", short: "NASA POWER", kind: "platform" },
  docker: { label: "Docker", kind: "platform", icon: "docker" },
  kubernetes: { label: "Kubernetes", kind: "platform", icon: "kubernetes" },
  aws: { label: "AWS", kind: "platform", icon: "amazonaws" },
  linux: { label: "Linux", kind: "platform", icon: "linux" },
  githubactions: { label: "GitHub Actions", short: "GH Actions", kind: "platform" },
  hyperledgerfabric: { label: "Hyperledger Fabric", short: "Hyperledger", kind: "platform" },
  precommit: { label: "pre-commit", kind: "platform" },
  ruff: { label: "Ruff", kind: "platform" },
  black: { label: "Black", kind: "platform" },
  isort: { label: "isort", kind: "platform" },

  // Methods & techniques
  cnns: { label: "CNNs", kind: "method" },
  imageprocessing: { label: "Image processing", short: "Image proc.", kind: "method" },
  statisticalmodelling: { label: "Statistical modelling", short: "Stat. modelling", kind: "method" },
  rag: { label: "Retrieval-augmented generation", short: "RAG", kind: "method" },
  restapis: { label: "REST APIs", kind: "method" },
  embeddings: { label: "Embeddings", kind: "method" },
  promptengineering: { label: "Prompt engineering", short: "Prompting", kind: "method" },
} as const satisfies Record<string, Technology>;

export const technologyKindLabel = {
  language: "Language",
  framework: "Framework",
  library: "Library",
  platform: "Platform",
  method: "Method",
} as const;
