import type { Metadata } from "next";
import { PageHeader } from "@/components/layout/PageHeader";
import { Container } from "@/components/ui/Container";
import { AdminGate } from "@/components/admin/AdminGate";
import { AdminNav } from "@/components/admin/AdminNav";
import { WritingConsole } from "@/components/admin/WritingConsole";

export const metadata: Metadata = {
  title: "Writing · Admin",
  robots: { index: false, follow: false },
};

export default function AdminWritingPage() {
  return (
    <>
      <PageHeader
        eyebrow="Private"
        title="Writing"
        intro="Add your LinkedIn posts here; they appear in the Writing section within about a minute. Medium stories arrive on their own from the RSS feed."
      />
      <section aria-label="Writing" className="py-16 sm:py-20">
        <Container>
          <AdminNav />
          <AdminGate>
            <WritingConsole />
          </AdminGate>
        </Container>
      </section>
    </>
  );
}
