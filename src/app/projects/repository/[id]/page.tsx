import { ArrowLeft, ArrowUpRight } from "lucide-react";
import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { ProjectAssistant } from "@/components/case-study/ProjectAssistant";
import { PublishedDocumentation } from "@/components/documentation/PublishedDocumentation";
import { PageHeader } from "@/components/layout/PageHeader";
import { GitHubIcon } from "@/components/ui/BrandIcons";
import { ButtonLink } from "@/components/ui/Button";
import { Container } from "@/components/ui/Container";
import { getPublishedDocumentation } from "@/lib/github-repositories";

type Params = Promise<{ id: string }>;

async function load(params: Params) {
  const { id } = await params;
  const numeric = Number(id);
  return Number.isInteger(numeric) && numeric > 0 ? getPublishedDocumentation(numeric) : null;
}

export async function generateMetadata({ params }: { params: Params }): Promise<Metadata> {
  const doc = await load(params);
  if (!doc) return { title: "Project not found" };
  return {
    title: `${doc.repository.name} — technical documentation`,
    description: doc.repository.description ?? `Technical documentation for ${doc.repository.full_name}.`,
  };
}

/**
 * Documentation page for a GitHub-sourced project without a hand-written case
 * study. Exists only once a documentation version has been approved and
 * published in the admin console.
 */
export default async function RepositoryDocumentationPage({ params }: { params: Params }) {
  const doc = await load(params);
  if (!doc) notFound();

  return (
    <>
      <PageHeader eyebrow="Technical documentation" title={doc.repository.name} intro={doc.repository.description ?? undefined}>
        <div className="mb-8 flex flex-wrap gap-3">
          <ButtonLink href="/#projects" variant="ghost" size="sm" className="-ml-4">
            <ArrowLeft aria-hidden className="size-4" /> Back to projects
          </ButtonLink>
          <ButtonLink href={doc.repository.html_url} variant="secondary" size="sm">
            <GitHubIcon className="size-4" /> View source <ArrowUpRight aria-hidden className="size-4" />
          </ButtonLink>
        </div>
      </PageHeader>
      <section aria-label="Documentation" className="py-14 sm:py-20">
        <Container className="max-w-5xl">
          <PublishedDocumentation doc={doc} headingLevel="h2" />
          <div id="assistant" className="mt-16 scroll-mt-24">
            <h2 className="font-display text-2xl font-medium text-foreground">Ask about this project</h2>
            <p className="mt-2 mb-6 max-w-2xl text-sm text-foreground-secondary">
              Answers come only from the approved documentation above, with a citation to the source file for every sentence.
            </p>
            <ProjectAssistant
              slug={`github-${doc.repository.id}`}
              projectTitle={doc.repository.name}
              suggestions={["Which API endpoints does it expose?", "How is the data modelled?", "How is it tested?"]}
              sections={[]}
            />
          </div>
        </Container>
      </section>
    </>
  );
}
