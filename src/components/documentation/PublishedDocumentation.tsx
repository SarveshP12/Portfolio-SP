import { ClassificationLegend, DocumentationSectionView } from "@/components/documentation/DocumentationView";
import type { PublishedDocumentation as Doc } from "@/types/documentation";

const dateFormat = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short", year: "numeric" });

/** Approved, published documentation for a project page. */
export function PublishedDocumentation({ doc, headingLevel = "h3" }: { doc: Doc; headingLevel?: "h2" | "h3" }) {
  const H = headingLevel;
  const sha = doc.version.commit_sha;
  return (
    <div className="space-y-10">
      <div className="space-y-2">
        <p className="text-sm text-foreground-secondary">
          Generated from the source of{" "}
          <a href={doc.repository.html_url} target="_blank" rel="noopener noreferrer" className="text-accent-secondary hover:underline">
            {doc.repository.full_name}
          </a>
          {sha && (
            <>
              {" "}at commit{" "}
              <a
                href={`${doc.repository.html_url}/tree/${sha}`}
                target="_blank"
                rel="noopener noreferrer"
                className="font-mono text-xs text-foreground hover:text-accent-secondary"
              >
                {sha.slice(0, 7)}
              </a>
            </>
          )}
          {doc.version.published_at && <> · reviewed and published {dateFormat.format(new Date(doc.version.published_at))}</>}.
        </p>
        <ClassificationLegend />
      </div>
      {doc.sections.map((section) => (
        <section key={section.key} aria-labelledby={`doc-${section.key}`} className="space-y-4">
          <H id={`doc-${section.key}`} className="font-display text-title text-foreground">
            {section.title}
          </H>
          <DocumentationSectionView section={section} repo={doc.repository.full_name} />
        </section>
      ))}
    </div>
  );
}
