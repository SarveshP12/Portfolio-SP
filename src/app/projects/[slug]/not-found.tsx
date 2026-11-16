import { ArrowLeft } from "lucide-react";
import { ButtonLink } from "@/components/ui/Button";
import { PageHeader } from "@/components/layout/PageHeader";

export default function ProjectNotFound() {
  return (
    <PageHeader
      eyebrow="404 · Project not found"
      title="There's no case study at this address."
      intro="It may have been renamed or removed. Browse the full list of projects instead."
    >
      <div className="mb-10">
        <ButtonLink href="/projects" variant="secondary" size="sm">
          <ArrowLeft aria-hidden className="size-4" />
          All projects
        </ButtonLink>
      </div>
    </PageHeader>
  );
}
