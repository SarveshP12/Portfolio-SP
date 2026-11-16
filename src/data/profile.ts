import type { Profile, SocialLink } from "@/types/content";

/**
 * Core identity. Only facts supplied by Sarvesh are recorded here.
 *
 * EDITABLE PLACEHOLDERS
 * - `cvPath`: add a PDF to /public (e.g. /public/cv/sarvesh-patil-cv.pdf) and
 *   set the path. While `null`, every CV action renders a disabled state.
 * - `socials[].href`: LinkedIn / GitHub URLs and a `mailto:` address.
 *   Links stay hidden or disabled until set.
 * - `phones`: shown publicly in the Contact section; delete entries to hide.
 */
export const profile: Profile = {
  name: "Sarvesh Patil",
  role: "Applied AI Engineer",
  wordmark: "SARVESH PATIL",
  tagline: "From data to intelligence. From models to real-world systems.",
  intro:
    "MSc Artificial Intelligence student at the University of Birmingham, focused on building intelligent, production-oriented AI systems that solve real-world problems.",
  portrait: {
    src: "/images/sarvesh-patil.png",
    alt: "Portrait of Sarvesh Patil wearing a navy suit, blue shirt and blue tie",
    width: 1194,
    height: 1317,
  },
  heroStack: [
    { id: "python", label: "Python" },
    { id: "pytorch", label: "PyTorch" },
    { id: "tensorflow", label: "TensorFlow" },
    { id: "openai", label: "OpenAI" },
    { id: "docker", label: "Docker" },
    { id: "kubernetes", label: "Kubernetes" },
    { id: "amazonaws", label: "AWS" },
    { id: "linux", label: "Linux" },
  ],
  summary:
    "I build intelligent systems that transform data into meaningful decisions — combining machine learning, computer vision, predictive intelligence and software engineering.",
  location: "Birmingham, United Kingdom",
  affiliation: {
    degree: "MSc Artificial Intelligence",
    institution: "University of Birmingham",
    country: "UK",
  },
  cvPath: null, // PLACEHOLDER
  socials: [
    { id: "linkedin", label: "LinkedIn", href: "https://www.linkedin.com/in/sarvesh-patil-sp1201/" },
    { id: "github", label: "GitHub", href: "https://github.com/SarveshP12" },
    { id: "email", label: "Email", href: "mailto:sarvesh.2005.1201@gmail.com" },
  ],
  phones: [
    { label: "UK", number: "+44 7721 300074" },
    { label: "India", number: "+91 98338 83314" },
  ],
};

export type ConfiguredSocialLink = SocialLink & { href: string };

export const configuredSocials: ConfiguredSocialLink[] = profile.socials.filter(
  (s): s is ConfiguredSocialLink => s.href !== null,
);

export const emailLink = configuredSocials.find((s) => s.id === "email") ?? null;
