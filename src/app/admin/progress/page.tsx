import type { Metadata } from "next";
import { PageHeader } from "@/components/layout/PageHeader";
import { Container } from "@/components/ui/Container";
import { AdminGate } from "@/components/admin/AdminGate";
import { AdminNav } from "@/components/admin/AdminNav";
import { ProgressConsole } from "@/components/admin/ProgressConsole";

export const metadata: Metadata = {
  title: "Progress · Admin",
  robots: { index: false, follow: false },
};

export default function AdminProgressPage() {
  return (
    <>
      <PageHeader
        eyebrow="Private"
        title="Project progress"
        intro="Evidence-based status suggestions per feature. Nothing is public until you approve it."
      />
      <section aria-label="Progress" className="py-16 sm:py-20">
        <Container>
          <AdminNav />
          <AdminGate>
            <ProgressConsole />
          </AdminGate>
        </Container>
      </section>
    </>
  );
}
