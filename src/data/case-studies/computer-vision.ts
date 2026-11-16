import type { CaseStudy } from "@/types/case-study";

/**
 * Computer Vision Projects — case study.
 *
 * Confirmed: YOLOv8 ball detector (~5,000 training images), CNN image
 * classification, classical edge detectors (completed), feature descriptors.
 * No evaluation metrics are shown until measured results are supplied.
 */
export const computerVisionCaseStudy: CaseStudy = {
  slug: "computer-vision-projects",
  overview: {
    problem: "Develop practical computer vision solutions for image understanding, feature extraction, object detection and image analysis.",
    features: [
      { title: "YOLOv8 ball detection", description: "An object detector trained on roughly 5,000 images." },
      { title: "CNN image classification", description: "Convolutional networks for classifying images." },
      { title: "Edge detection", description: "Sobel, Roberts, Prewitt, Laplacian and Canny operators compared." },
      { title: "Feature descriptors", description: "Traditional visual feature extraction." },
    ],
    audience: "Coursework and independent experiments in computer vision and deep learning.",
  },
  implementation: [
    { layer: "ml", summary: "Deep-learning detection and classification alongside classical image processing.", tools: ["YOLOv8", "TensorFlow", "CNNs"] },
    { layer: "stack", summary: "Python tooling for image processing, numerics and visualisation.", tools: ["Python", "OpenCV", "NumPy", "Matplotlib"] },
  ],
  workflows: [
    {
      id: "edges",
      kind: "ml",
      title: "Classical edge-detection comparison",
      basis: "conceptual",
      mermaid: `flowchart LR
  A[Input image] --> B[Grayscale & smoothing]
  B --> C[Sobel]
  B --> D[Roberts]
  B --> E[Prewitt]
  B --> F[Laplacian]
  B --> G[Canny]
  C & D & E & F & G --> H[Compare edge maps]`,
      steps: [
        "An image is converted and prepared for gradient operators.",
        "Five classical operators are applied: Sobel, Roberts, Prewitt, Laplacian and Canny.",
        "The resulting edge maps are compared side by side.",
      ],
    },
  ],
  progress: [
    { name: "Edge-detection experiments", description: "Sobel, Roberts, Prewitt, Laplacian and Canny.", status: "completed" },
    { name: "YOLOv8 ball detector", description: "Trained on approximately 5,000 images.", status: "unverified" },
    { name: "CNN image classification", description: "Classification experiments with TensorFlow.", status: "unverified" },
    { name: "Feature descriptors", description: "Traditional visual feature extraction.", status: "unverified" },
  ],
  assistant: {
    suggestedQuestions: ["How was the ball detector trained?", "How do the edge detectors compare?", "Which CNN architectures were tried?"],
  },
};
