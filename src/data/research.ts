import type { Publication, ResearchInterest } from "@/types/content";

/**
 * Research & Exploration content.
 *
 * Rules:
 * - `publications` holds ONLY papers Sarvesh authored or co-authored.
 * - Never fill DOI / links / dates from memory — paste them from the publisher.
 */

export const researchSection = {
  eyebrow: "Research & Exploration",
  heading: { lead: "Exploring Beyond the", highlight: "Implementation." },
  supportingText:
    "Research, technical investigations and ideas that shape how I approach intelligent systems.",
};

export const publications: Publication[] = [
  {
    id: "chaotic-cryptography-aist-2025",
    title:
      "The Evolution of Chaotic Cryptography: A Comparative Study of Fixed Versus ML-Optimized Parameters",
    // As listed on IEEE Xplore / Crossref.
    authors: ["Nishil Jain", "Samrudhi Patil", "Sarvesh Patil", "Preeti Godabole", "Divyang Jadav"],
    self: "Sarvesh Patil",
    venue: "AIST 2025",
    venueFull: "2025 7th International Conference on Artificial Intelligence and Speech Technology (AIST)",
    publisher: "IEEE",
    year: "2025",
    publishedOn: "27 Nov 2025", // Crossref publication date
    pages: "1–6",
    status: "published",
    // Transcribed from the IEEE Xplore abstract (final sentence pending — paste it in full).
    abstract:
      "With the increasing deployment of biometric authentication, ensuring iris images against unauthorized access is crucial. This paper presents a comparative study between the traditional hybrid chaotic encryption approach, which combines Henon and Logistic maps by taking fixed parameters, and the machine learning-integrated approach in which XGBoost regression models are used to predict optimal parameters (a, b, r) for every image. In this regard, the conventional scheme has yielded a correlation of 0.01778 between adjacent pixels of the encrypted image, an encrypted entropy of 7.9816, and perfect reconstruction with PSNR = ∞ and SSIM = 1.0000. The ML-integrated approach further reduced the correlation to 0.001761, increased the entropy to 7.9921, and improved the histogram uniformity from 0.9991 to 1.0000 as compared to the results with default parameters. Moreover, the integrated Random Forest-based attack detector resulted in an accuracy of 94.05%, hence further enhancing robustness. Though both approaches have ensured zero reconstruction error, the ML-assisted scheme guaranteed higher unpredictability, increased key space, and superior statistical performance.",
    contributions: [
      "Compares a fixed-parameter hybrid Henon–Logistic chaotic cipher against an ML-optimised variant for iris-image encryption.",
      "Uses XGBoost regression to predict per-image chaotic-map parameters (a, b, r) instead of fixed defaults.",
      "Adds a Random Forest-based attack detector alongside the encryption pipeline.",
      "Shows both schemes reconstruct losslessly, while the ML-assisted scheme improves statistical security metrics.",
    ],
    results: [
      { metric: "Pixel correlation", baseline: "0.01778", proposed: "0.001761", note: "↓ better" },
      { metric: "Encrypted entropy", baseline: "7.9816", proposed: "7.9921", note: "max 8" },
      { metric: "Histogram uniformity", baseline: "0.9991", proposed: "1.0000" },
      { metric: "Attack detection", baseline: null, proposed: "94.05%", note: "RF" },
    ],
    keywords: ["Chaotic encryption", "Henon map", "Logistic map", "XGBoost", "Biometric security"],
    href: "https://ieeexplore.ieee.org/document/11441576",
    doi: "10.1109/AIST68591.2025.11441576",
    pdfUrl: null, // IEEE full text is behind access control; add only an open/author copy
  },
];

export const researchInterests: ResearchInterest[] = [
  {
    id: "predictive-maintenance",
    title: "Predictive Maintenance & RUL",
    description:
      "Estimating Remaining Useful Life from sensor streams so maintenance is planned before failure, not after it.",
    specialisation: "predictive",
    topics: ["Degradation modelling", "Time series", "Prognostics"],
  },
  {
    id: "computer-vision",
    title: "Computer Vision & Deep Learning",
    description:
      "Models that detect, classify and extract structure from images — and stay reliable outside the benchmark.",
    specialisation: "vision",
    topics: ["Detection", "Segmentation", "CNNs"],
  },
  {
    id: "machine-learning",
    title: "Machine Learning",
    description:
      "Learning from tabular and structured data with an emphasis on sound evaluation, tuning and interpretability.",
    specialisation: "predictive",
    topics: ["Gradient boosting", "Optimisation", "Evaluation"],
  },
  {
    id: "generative-ai",
    title: "Generative AI & RAG",
    description:
      "Grounding language models in retrieved knowledge so answers are traceable to the documents behind them.",
    specialisation: "generative",
    topics: ["Retrieval", "Embeddings", "LLM evaluation"],
  },
  {
    id: "energy-systems",
    title: "Intelligent Energy Systems",
    description:
      "Applying forecasting and optimisation to renewable generation, demand and decentralised energy trading.",
    specialisation: "engineering",
    topics: ["Solar forecasting", "Energy markets", "Optimisation"],
  },
  {
    id: "decision-support",
    title: "Data-Driven Decision Support",
    description:
      "Turning model outputs into signals people can act on — with uncertainty and context made visible.",
    specialisation: "engineering",
    topics: ["Analytics", "Uncertainty", "Dashboards"],
  },
];
