import type { CaseStudy } from "@/types/case-study";

/**
 * Turbofan Engine Digital Twin — case study.
 *
 * Confirmed facts only: a digital-twin-style engine health monitor that
 * analyses multivariate telemetry, estimates degradation and predicts RUL,
 * exploring the concepts listed in data/projects.ts.
 * Diagrams are CONCEPTUAL — the pipeline those concepts imply, not a claim
 * about the code. Replace with the real design and set basis: "verified".
 */
export const turbofanCaseStudy: CaseStudy = {
  slug: "turbofan-engine-digital-twin",
  overview: {
    problem:
      "Aircraft engines generate multivariate telemetry across operating cycles. Maintenance teams need to estimate component degradation and predict remaining useful life before critical failures occur.",
    objectives: [
      "Ingest flight-cycle telemetry and sensor readings",
      "Estimate engine health indicators",
      "Predict Remaining Useful Life (RUL)",
      "Simulate degradation trajectories",
      "Compare maintenance interventions under different operating scenarios",
      "Quantify uncertainty in predictions",
      "Explain which sensor trends drive degradation forecasts",
    ],
    solution:
      "A digital-twin-style aircraft engine health monitoring platform that analyses multivariate telemetry, estimates degradation and predicts remaining useful life.",
    audience: "Predictive maintenance for aircraft engines.",
    features: [
      { title: "Remaining Useful Life prediction", description: "Estimate how long an engine can run before maintenance is needed." },
      { title: "Degradation modelling", description: "Track how engine health changes over operating cycles." },
      { title: "Uncertainty estimation", description: "Express how confident each prediction is." },
      { title: "Sensor trend analysis", description: "Surface the sensor signals that move as an engine degrades." },
      { title: "Maintenance scenario simulation", description: "Explore 'what if' maintenance decisions against predicted health." },
    ],
  },
  architecture: {
    basis: "conceptual",
    caption: "The monitoring pipeline implied by the project's stated capabilities.",
    nodes: [
      { id: "telemetry", label: "Engine telemetry", kind: "data", description: "Multivariate sensor readings per operating cycle.", x: 0, y: 100 },
      { id: "prep", label: "Preprocessing", kind: "process", description: "Cleans and prepares telemetry; sensor trend analysis.", details: ["Sensor trend analysis"], x: 230, y: 100 },
      { id: "degradation", label: "Degradation model", kind: "model", description: "Models how engine health changes over time.", x: 460, y: 0 },
      { id: "rul", label: "RUL estimator", kind: "model", description: "Predicts remaining useful life, with uncertainty.", details: ["Uncertainty estimation"], x: 460, y: 200 },
      { id: "scenarios", label: "Scenario simulation", kind: "process", description: "Tests maintenance scenarios against predictions.", x: 700, y: 100 },
      { id: "dashboard", label: "Health monitor", kind: "client", description: "Where engine health and predictions are reviewed.", x: 930, y: 100 },
    ],
    edges: [
      { id: "e1", source: "telemetry", target: "prep", animated: true },
      { id: "e2", source: "prep", target: "degradation" },
      { id: "e3", source: "prep", target: "rul" },
      { id: "e4", source: "degradation", target: "scenarios" },
      { id: "e5", source: "rul", target: "scenarios", label: "RUL ± uncertainty" },
      { id: "e6", source: "scenarios", target: "dashboard" },
    ],
  },
  workflows: [
    {
      id: "ml",
      kind: "ml",
      title: "From telemetry to a maintenance decision",
      basis: "conceptual",
      mermaid: `flowchart LR
  A[Engine telemetry] --> B[Preprocessing]
  B --> C[Sensor trends]
  B --> D[Degradation model]
  D --> E[RUL estimate]
  E --> F{Uncertainty}
  F --> G[Maintenance scenarios]
  G --> H[Health monitor]`,
      steps: [
        "Telemetry from each operating cycle is cleaned and prepared.",
        "Sensor trends show which signals move as the engine degrades.",
        "A degradation model tracks health over time and feeds the RUL estimate.",
        "Each RUL estimate carries an uncertainty, so decisions can account for confidence.",
        "Maintenance scenarios are compared against the predictions and shown in the health monitor.",
      ],
    },
  ],
  progress: [
    { name: "RUL prediction", description: "Predict remaining useful life from telemetry.", status: "planned" },
    { name: "Degradation modelling", description: "Model health over operating cycles.", status: "planned" },
    { name: "Uncertainty estimation", description: "Confidence for each prediction.", status: "planned" },
    { name: "Scenario simulation", description: "Compare maintenance options.", status: "planned" },
  ],
  assistant: {
    suggestedQuestions: [
      "How is remaining useful life estimated?",
      "Why include uncertainty in the predictions?",
      "What does the scenario simulation do?",
    ],
  },
};
