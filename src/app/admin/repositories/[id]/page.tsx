import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { Container } from "@/components/ui/Container";
import { RepositoryDetailView } from "@/components/admin/RepositoryDetailView";

export const metadata: Metadata = {
  title: "Repository · Admin",
  robots: { index: false, follow: false },
};

export default async function AdminRepositoryPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const numericId = Number(id);
  if (!Number.isInteger(numericId) || numericId <= 0) notFound();

  return (
    <section aria-label="Repository" className="pb-20 pt-[calc(var(--nav-height)+3rem)]">
      <Container>
        <RepositoryDetailView id={numericId} />
      </Container>
    </section>
  );
}
