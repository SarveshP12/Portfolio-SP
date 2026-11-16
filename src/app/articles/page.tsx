import type { Metadata } from "next";
import { getArticles, writingSection } from "@/data/articles";
import { PageHeader } from "@/components/layout/PageHeader";
import { WritingExplorer } from "@/components/content/writing/WritingExplorer";
import { Container } from "@/components/ui/Container";

export const metadata: Metadata = {
  title: "Writing",
  description: "LinkedIn posts and Medium articles by Sarvesh Patil on AI, machine learning, computer vision and engineering.",
};

export default async function ArticlesPage() {
  const { heading, supportingText } = writingSection;
  const articles = await getArticles();

  return (
    <>
      <PageHeader
        eyebrow="Writing Archive"
        title={
          <>
            {heading.lead} <span className="text-gradient-accent">{heading.highlight}</span>
          </>
        }
        intro={supportingText}
      />
      <section aria-label="All writing" className="py-16 sm:py-20">
        <Container>
          <WritingExplorer articles={articles} layout="archive" pageSize={9} cardHeadingLevel="h2" />
        </Container>
      </section>
    </>
  );
}
