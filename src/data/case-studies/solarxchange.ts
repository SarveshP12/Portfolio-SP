import type { CaseStudy } from "@/types/case-study";

/**
 * SolarXchange — case study.
 *
 * Confirmed: Hyperledger Fabric for carbon credit tokenisation, Solcast and
 * NASA POWER for solar estimation, Supabase for application data, cron jobs
 * for processing, a 0.9 kg CO₂/kWh emission factor, and a 23-paper
 * literature review. The architecture diagram is CONCEPTUAL (how those parts
 * relate), not a record of the actual code.
 */
export const solarxchangeCaseStudy: CaseStudy = {
  slug: "solarxchange",
  overview: {
    problem:
      "Traditional energy systems make it difficult for small-scale renewable producers to trade surplus electricity transparently and to demonstrate the environmental value of their generation.",
    objectives: [
      "Design a peer-to-peer energy trading architecture",
      "Tokenise carbon credits on a permissioned blockchain",
      "Estimate solar generation from external energy data",
      "Quantify avoided CO₂ emissions",
    ],
    solution:
      "A blockchain-based renewable energy trading platform with carbon-credit tracking: generation estimates feed avoided-emission calculations, which back carbon credits tokenised on Hyperledger Fabric.",
    features: [
      { title: "Peer-to-peer trading", description: "Producers and consumers trade surplus renewable energy directly." },
      { title: "Carbon credit tokenisation", description: "Credits for avoided emissions are issued on Hyperledger Fabric." },
      { title: "Solar estimation", description: "Generation estimated from Solcast and NASA POWER data." },
      { title: "Emission accounting", description: "Avoided CO₂ calculated with a 0.9 kg CO₂/kWh grid factor." },
    ],
    audience: "Small-scale renewable energy producers and consumers.",
  },
  implementation: [
    {
      layer: "architecture",
      summary: "Peer-to-peer trading on top of a permissioned ledger, with off-chain application data and scheduled data processing.",
      points: ["Research-led design informed by a literature review of 23 papers"],
    },
    { layer: "backend", summary: "Scheduled cron jobs process energy data and run emission calculations.", tools: ["Cron jobs"] },
    { layer: "database", summary: "Application data is stored in Supabase.", tools: ["Supabase"] },
    { layer: "apis", summary: "Solar generation is estimated from external energy-data APIs.", tools: ["Solcast", "NASA POWER"] },
    {
      layer: "stack",
      summary: "Carbon credits are tokenised on a permissioned blockchain.",
      points: ["Avoided emissions = energy generated × 0.9 kg CO₂/kWh"],
      tools: ["Hyperledger Fabric"],
    },
  ],
  architecture: {
    basis: "conceptual",
    caption: "How SolarXchange's confirmed components relate to each other.",
    nodes: [
      { id: "solcast", label: "Solcast", kind: "external", description: "Solar irradiance and generation estimates.", x: 0, y: 0 },
      { id: "nasa", label: "NASA POWER", kind: "external", description: "Solar and meteorological data.", x: 0, y: 160 },
      { id: "cron", label: "Scheduled jobs", kind: "process", description: "Cron jobs that fetch and process energy data.", x: 250, y: 80 },
      { id: "supabase", label: "Supabase", kind: "data", description: "Application data.", x: 500, y: 0 },
      { id: "carbon", label: "Carbon calculation", kind: "process", description: "Avoided CO₂ from generated energy.", details: ["Factor: 0.9 kg CO₂/kWh"], x: 500, y: 160 },
      { id: "fabric", label: "Hyperledger Fabric", kind: "data", description: "Ledger for tokenised carbon credits and trades.", x: 760, y: 160 },
      { id: "app", label: "Trading platform", kind: "client", description: "Where producers and consumers trade energy.", x: 760, y: 0 },
    ],
    edges: [
      { id: "e1", source: "solcast", target: "cron" },
      { id: "e2", source: "nasa", target: "cron" },
      { id: "e3", source: "cron", target: "supabase", label: "estimates" },
      { id: "e4", source: "cron", target: "carbon", animated: true },
      { id: "e5", source: "carbon", target: "fabric", label: "credits" },
      { id: "e6", source: "supabase", target: "app" },
    ],
  },
  workflows: [
    {
      id: "carbon",
      kind: "data",
      title: "From sunlight to carbon credits",
      basis: "conceptual",
      mermaid: `flowchart LR
  A[Solcast / NASA POWER] --> B[Scheduled jobs]
  B --> C[Generation estimate]
  C --> D["Avoided CO₂ = kWh × 0.9 kg"]
  D --> E[Carbon credit token]
  E --> F[(Hyperledger Fabric)]`,
      steps: [
        "Scheduled jobs pull solar data from Solcast and NASA POWER.",
        "The data becomes an estimate of the energy generated.",
        "Avoided emissions are calculated at 0.9 kg CO₂ per kWh.",
        "Those avoided emissions back carbon credit tokens recorded on Hyperledger Fabric.",
      ],
    },
  ],
  progress: [
    { name: "Literature review", description: "Review of 23 research papers on blockchain energy trading and carbon credits.", status: "completed" },
    { name: "Technical architecture", description: "Blockchain-based trading and carbon-credit architecture.", status: "completed" },
    { name: "Solar estimation integration", description: "Solcast and NASA POWER data.", status: "unverified" },
    { name: "Carbon credit tokenisation", description: "Credits issued on Hyperledger Fabric.", status: "unverified" },
    { name: "Peer-to-peer trading", description: "Trading between producers and consumers.", status: "unverified" },
  ],
  assistant: {
    suggestedQuestions: ["Why use Hyperledger Fabric for carbon credits?", "How are avoided emissions calculated?", "Where does the solar data come from?"],
  },
};
