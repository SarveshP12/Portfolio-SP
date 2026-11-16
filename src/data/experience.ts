import type { ExperienceEntry } from "@/types/content";

/** Experience & Leadership section copy. */
export const experienceSection = {
  eyebrow: "Beyond the Code",
  heading: { lead: "Experience That Shapes", highlight: "How I Build." },
  supportingText: "Technical work, collaboration and leadership across different environments.",
};

/**
 * Experience & leadership timeline.
 *
 * CONTENT RULES
 * - Only details Sarvesh has confirmed. No metrics, impact figures or
 *   achievements; no confidential client detail.
 * - Collaborative work is described as contribution, never ownership.
 * - `null` / empty values render as visible placeholders. Search for
 *   PLACEHOLDER to fill them in.
 */
export const experience: ExperienceEntry[] = [
  // ── Professional ──
  {
    id: "wipro",
    kind: "work",
    role: "Backend Developer Intern",
    area: null,
    organisation: "Wipro Limited",
    organisationDetail: null,
    period: "Jan 2026 – Apr 2026",
    location: "Navi Mumbai, India",
    client: "ICICI Bank",
    projects: [
      { label: "BankingSystem", slug: null },
      { label: "iPaL", slug: "ipal" },
    ],
    summary:
      "Backend internship in banking technology for client ICICI Bank. Contributed to BankingSystem — a backend banking application that manages customer information, accounts and financial transactions through structured REST APIs, with database persistence and security.",
    responsibilities: [
      "Developed backend functionality in Java and Spring Boot, including REST API development.",
      "Worked on customer, account and transaction-related backend modules.",
      "Used Spring Security for authentication and authorisation.",
      "Worked with Spring Data JPA and MySQL for database operations.",
      "Worked with Python on a file-reading API and an agentic chatbot.",
    ],
    focus: ["Software engineering", "Banking technology", "Application development", "Collaboration with technical teams"],
    technologies: ["java", "springboot", "restapis", "springsecurity", "springdatajpa", "mysql", "python"],
    skills: [],
  },

  // ── Leadership ──
  {
    id: "placement-treasurer",
    kind: "leadership",
    role: "Treasurer",
    area: null,
    organisation: "Placement Committee",
    organisationDetail: "NMIMS University",
    period: "2025 – 2026",
    location: "Navi Mumbai, India",
    client: null,
    projects: [],
    summary: null,
    responsibilities: [
      "Financial coordination and budget management.",
      "Support for placement-related activities and operational planning.",
      "Coordination with committee members.",
    ],
    focus: [],
    technologies: [],
    skills: [],
  },
  {
    id: "junior-placement",
    kind: "leadership",
    role: "Core Member",
    area: null,
    organisation: "Junior Placement Committee",
    organisationDetail: "NMIMS University",
    period: "Nov 2024 – Mar 2025",
    location: "Navi Mumbai, India",
    client: null,
    projects: [],
    summary: null,
    responsibilities: ["Supported placement-related coordination.", "Assisted with student engagement and committee operations."],
    focus: [],
    technologies: [],
    skills: [],
  },
  {
    id: "gdg",
    kind: "leadership",
    role: "Logistics Head & Advisor",
    area: null,
    organisation: "Google Developer Group on Campus",
    organisationDetail: "NMIMS University",
    period: "2024 – 2025",
    location: "Navi Mumbai, India",
    client: null,
    projects: [],
    summary: null,
    responsibilities: [
      "Coordinated logistics for technical events and activities.",
      "Supported event execution and operational planning.",
      "As advisor, supported the organising team with guidance on event execution and community activities.",
    ],
    focus: [],
    technologies: [],
    skills: [],
  },
  {
    id: "sports-logistics",
    kind: "leadership",
    role: "Logistics",
    area: null,
    organisation: "Sports Committee",
    organisationDetail: "NMIMS University",
    period: "Sep 2024 – Jan 2025",
    location: "Navi Mumbai, India",
    client: null,
    projects: [],
    summary: null,
    responsibilities: ["Assisted with sports event logistics.", "Supported coordination and on-ground operations."],
    focus: [],
    technologies: [],
    skills: [],
  },
];
