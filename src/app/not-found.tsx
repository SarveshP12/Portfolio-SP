import { ArrowLeft } from "lucide-react";
import { ButtonLink } from "@/components/ui/Button";
import { PageHeader } from "@/components/layout/PageHeader";

export default function NotFound() {
  return (
    <PageHeader
      eyebrow="404 · Not found"
      title="This page doesn't exist."
      intro="The link may be out of date, or the page may have moved."
    >
      <div className="mb-10">
        <ButtonLink href="/" variant="secondary" size="sm">
          <ArrowLeft aria-hidden className="size-4" />
          Back to home
        </ButtonLink>
      </div>
    </PageHeader>
  );
}
