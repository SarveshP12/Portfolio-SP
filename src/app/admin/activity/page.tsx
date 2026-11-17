import type { Metadata } from "next";
import { PageHeader } from "@/components/layout/PageHeader";
import { Container } from "@/components/ui/Container";
import { ActivityDashboard } from "@/components/admin/ActivityDashboard";
import { AdminGate } from "@/components/admin/AdminGate";
import { AdminNav } from "@/components/admin/AdminNav";

export const metadata: Metadata = {
  title: "Activity · Admin",
  robots: { index: false, follow: false },
};

export default function AdminActivityPage() {
  return (
    <>
      <PageHeader eyebrow="Private" title="Engineering activity" intro="Commits, pull requests, issues, releases and CI runs ingested from GitHub." />
      <section aria-label="Activity" className="py-16 sm:py-20">
        <Container>
          <AdminNav />
          <AdminGate>
            <ActivityDashboard />
          </AdminGate>
        </Container>
      </section>
    </>
  );
}
