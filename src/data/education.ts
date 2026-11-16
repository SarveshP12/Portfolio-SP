import type { EducationEntry, EducationSectionContent } from "@/types/content";

export const educationSection: EducationSectionContent = {
  eyebrow: "Academic Journey",
  heading: { lead: "Where the Foundations", highlight: "Were Built." },
  supportingText: "Two institutions. Two stages of growth. One continuous journey into intelligent systems.",
};

/**
 * Education entries, in chronological order (the first is selected by default).
 *
 * BEFORE PUBLISHING — confirm:
 * - `period` for both institutions (2022–2026 and 2026–2027 are provisional).
 * - Any highlight with `value: null` shows "To be confirmed" (or its `pendingText`).
 * - Birmingham `subjects.items`: replace with the confirmed module list.
 *
 * IMAGES — supplied by Sarvesh in /public/images/education/.
 * - `focus` sets where the photo is cropped in the panel (CSS object-position).
 * - `credit` adds a small attribution badge; use it for licensed third-party photos.
 */
export const education: EducationEntry[] = [
  {
    id: "nmims",
    shortName: "NMIMS University",
    institution: "NMIMS University",
    institutionFull: "Narsee Monjee Institute of Management Studies",
    location: "Kharghar, Navi Mumbai, India",
    award: "B.Tech",
    field: "Computer Engineering",
    qualification: "Bachelor of Technology — Computer Engineering",
    period: "2022 – 2026",
    status: "completed",
    summary:
      "Built a strong foundation in computer systems, software development and problem solving, which led to my deeper interest in Artificial Intelligence and intelligent systems.",
    image: {
      src: "/images/education/nmims-campus.png",
      alt: "NMIMS University campus building at dusk",
      width: 1672,
      height: 941,
      focus: "50% 45%",
      credit: null,
    },
    highlights: [
      { label: "CGPA", value: "2.93 / 4", icon: "grade" },
      { label: "Key Focus", value: "Software, Systems, AI", icon: "focus" },
      { label: "Notable Work", value: "SolarXchange, TrekTrail", icon: "work" },
    ],
    subjects: {
      title: "Key Coursework",
      items: [
        "Data Structures & Algorithms",
        "Computer Networks",
        "Database Systems",
        "Operating Systems",
        "Machine Learning",
        "Computer Vision",
      ],
    },
    feature: {
      title: "University Involvement",
      items: [
        "Treasurer — Placement Committee",
        "Core Member — Junior Placement Committee",
        "Logistics — Sports Committee",
        "Logistics Head & Advisor — Google Developer Group",
      ],
    },
  },
  {
    id: "birmingham",
    shortName: "University of Birmingham",
    institution: "University of Birmingham",
    institutionFull: null,
    location: "Birmingham, United Kingdom",
    award: "MSc",
    field: "Artificial Intelligence",
    qualification: "MSc Artificial Intelligence",
    period: "2026 – 2027",
    status: "in-progress",
    summary:
      "Advancing from an engineering foundation into machine learning, computer vision and data-intensive AI, with a focus on systems that hold up in the real world.",
    image: {
      src: "/images/education/uob-campus.png",
      alt: "Old Joe clock tower and the Aston Webb building at the University of Birmingham at dusk",
      width: 1550,
      height: 1014,
      focus: "0% 50%",
      credit: null,
    },
    highlights: [
      { label: "Status", value: "In progress", icon: "status" },
      { label: "Key Focus", value: "ML, Vision, Data-Intensive AI", icon: "focus" },
      { label: "Results", value: null, icon: "grade", pendingText: "Not yet available" }, // only once verified
    ],
    subjects: {
      title: "Modules",
      items: [
        "Machine Learning & Predictive Modelling",
        "Computer Vision & Imaging",
        "Neural Computation",
        "Data-Intensive AI",
        "Data Visualisation",
        "Distributed Computing",
      ],
    },
    feature: {
      title: "Current Academic Focus",
      items: [
        "Machine learning",
        "Computer vision",
        "Neural networks",
        "Data-intensive AI",
        "Predictive intelligence",
      ],
    },
  },
];
