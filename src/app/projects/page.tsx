import type { Metadata } from "next";
import { projects } from "@/data/projects";
import { PageHeader } from "@/components/layout/PageHeader";
import { ProjectExplorer } from "@/components/content/ProjectExplorer";
import { Container } from "@/components/ui/Container";

export const metadata: Metadata = {
  title: "Projects",
  description:
    "Projects by Sarvesh Patil exploring artificial intelligence, data, software engineering and real-world applications.",
};

export default function ProjectsPage() {
  return (
    <>
      <PageHeader
        eyebrow="Selected Engineering Work"
        title={
          <>
            Ideas, Experiments and <span className="text-gradient-accent">Systems Built.</span>
          </>
        }
        intro="A collection of projects exploring the intersection of artificial intelligence, data, software engineering and real-world applications."
      />
      <div className="py-16 sm:py-20">
        <Container>
          <ProjectExplorer projects={projects} />
        </Container>
      </div>
    </>
  );
}
