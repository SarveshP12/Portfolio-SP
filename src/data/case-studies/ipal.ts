import type { CaseStudy } from "@/types/case-study";

/**
 * iPaL — case study.
 *
 * Confirmed facts only: a RAG chatbot over banking policy documents and FAQs,
 * built with Python, Gemini and Qdrant. Progress reflects the issues recorded
 * during development (empty vector store, retrieval, quota limits).
 * Diagrams are CONCEPTUAL (how those confirmed parts fit together in a RAG
 * system) — replace with the real architecture and set basis: "verified".
 * Not included until supplied: schema, files, endpoints, metrics, decisions.
 */
export const ipalCaseStudy: CaseStudy = {
  slug: "ipal",
  overview: {
    problem:
      "Banking policy documents and FAQs can be difficult to navigate. People need a conversational system that finds the relevant information in a document repository and answers in context.",
    objectives: [
      "Ingest banking policy documents and FAQs",
      "Store document embeddings in Qdrant",
      "Retrieve relevant passages through semantic search",
      "Generate contextual answers with Google Gemini",
      "Connect the retrieval pipeline to a chatbot interface",
    ],
    solution:
      "An AI-powered chatbot that answers questions using ICICI Bank policy documents and frequently asked questions, combining semantic retrieval with a language model.",
    audience: "Enterprise banking — an assistant prototype for navigating policy documents and FAQs.",
    features: [
      { title: "Document retrieval", description: "Finds the passages in policy documents that relate to a question." },
      { title: "Semantic search", description: "Matches questions to content by meaning rather than exact keywords." },
      { title: "Backend API", description: "Serves the chatbot through a backend service." },
    ],
  },
  implementation: [
    {
      layer: "ml",
      summary: "Retrieval-augmented generation: relevant document passages are retrieved and given to the language model as context.",
      tools: ["Python", "Gemini", "RAG"],
    },
    {
      layer: "database",
      summary: "A vector database stores document embeddings for semantic search.",
      tools: ["Qdrant"],
    },
    {
      layer: "backend",
      summary: "A backend API connects the chat interface to retrieval and generation. Framework details to be added.",
    },
  ],
  architecture: {
    basis: "conceptual",
    caption: "How the confirmed components of iPaL fit together in a retrieval-augmented system.",
    nodes: [
      { id: "user", label: "User", kind: "client", description: "Asks a question about a policy or FAQ.", x: 0, y: 140 },
      { id: "api", label: "Backend API", kind: "service", description: "Receives the question, orchestrates retrieval and generation, returns the answer.", details: ["Framework: to be confirmed"], x: 250, y: 140 },
      { id: "qdrant", label: "Qdrant", kind: "data", description: "Vector database holding embedded document passages.", details: ["Semantic similarity search over passages"], x: 520, y: 40 },
      { id: "gemini", label: "Gemini", kind: "external", description: "Language model that writes the answer from the retrieved passages.", x: 520, y: 240 },
      { id: "docs", label: "Policy docs & FAQs", kind: "data", description: "Source content the chatbot answers from.", x: 250, y: -60 },
    ],
    edges: [
      { id: "e1", source: "user", target: "api", label: "question" },
      { id: "e2", source: "api", target: "qdrant", label: "semantic search" },
      { id: "e3", source: "docs", target: "qdrant", label: "embedded passages" },
      { id: "e4", source: "api", target: "gemini", label: "question + context", animated: true },
    ],
  },
  workflows: [
    {
      id: "query",
      kind: "api",
      title: "Answering a question",
      basis: "conceptual",
      mermaid: `sequenceDiagram
  participant U as User
  participant A as Backend API
  participant Q as Qdrant
  participant G as Gemini
  U->>A: Question
  A->>Q: Semantic search
  Q-->>A: Relevant passages
  A->>G: Question + passages
  G-->>A: Grounded answer
  A-->>U: Answer`,
      steps: [
        "The user's question reaches the backend API.",
        "The API searches Qdrant for the passages closest in meaning to the question.",
        "The question and those passages are sent to Gemini together.",
        "Gemini writes an answer grounded in the retrieved passages, which is returned to the user.",
      ],
    },
  ],
  progress: [
    {
      name: "Document ingestion into Qdrant",
      description: "Embed policy documents and FAQs and load them into the vector store.",
      status: "in-progress",
      evidence: { label: "Vector collection was empty during testing — ingestion being completed" },
    },
    {
      name: "Semantic retrieval",
      description: "Return the passages most relevant to a question (rag_service.py).",
      status: "in-progress",
      evidence: { label: "Retrieval not yet returning correct results" },
    },
    {
      name: "Answer generation with Gemini",
      description: "Generate grounded answers from retrieved context.",
      status: "blocked",
      evidence: { label: "Gemini API quota limit (HTTP 429) during testing" },
    },
    {
      name: "Chat interface",
      description: "Conversational front end for the assistant (ChatContainer.tsx).",
      status: "in-progress",
      evidence: { label: "Some components still incomplete" },
    },
  ],

  assistant: {
    suggestedQuestions: [
      "How does iPaL find the right policy passage?",
      "Why use a vector database here?",
      "How are answers kept grounded in the documents?",
    ],
  },
};
