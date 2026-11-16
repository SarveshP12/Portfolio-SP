import type { AboutContent } from "@/types/content";

/**
 * About Me section copy. Edit freely — the section renders whatever is here.
 * Only facts Sarvesh has supplied are stated; nothing is embellished.
 */
export const about: AboutContent = {
  eyebrow: "About Me",
  greeting: "Hi, I’m",
  intro:
    "I’m an MSc Artificial Intelligence student at the University of Birmingham, passionate about engineering intelligent systems that solve complex, real-world problems. My interests span applied machine learning, computer vision, distributed AI, and building production-ready AI applications.",
  outro:
    "Beyond code, I enjoy exploring emerging technologies, collaborating on ambitious projects, and turning ideas into working products.",

  focusTags: [
    { label: "Applied AI", icon: "applied" },
    { label: "Computer Vision", icon: "vision" },
    { label: "Distributed AI", icon: "distributed" },
    { label: "Predictive Modelling", icon: "predictive" },
    { label: "AI Systems Engineering", icon: "systems" },
  ],

  achievementsTitle: "Selected Achievements",
  achievements: [
    { title: "Research Publication", detail: "— AIST 2025" },
    // Only change to "— National Shortlist" if that matches the selection stage reached.
    { title: "Smart India Hackathon", detail: "— Shortlisted" },
    { title: "GDG on Campus", detail: "— Logistics Head & Advisor (2024–25)" },
  ],

  facts: [
    { label: "Education", icon: "education", lines: ["MSc Artificial Intelligence", "University of Birmingham"] },
    { label: "Background", icon: "background", lines: ["B.Tech (Computer Engineering)", "NMIMS University"] },
    { label: "From", icon: "from", lines: ["Navi Mumbai, India"] },
    { label: "Based In", icon: "based", lines: ["Birmingham, UK"] },
  ],

  focusAreasTitle: "Technical Interests & Specialisations",
  focusAreas: [
    "Computer Vision & Deep Learning",
    "Applied Machine Learning",
    "Data Engineering & Distributed Computing",
    "Generative AI & RAG Systems",
  ],
};
