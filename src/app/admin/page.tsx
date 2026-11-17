import type { Metadata } from "next";
import { Suspense } from "react";
import { PageHeader } from "@/components/layout/PageHeader";
import { Container } from "@/components/ui/Container";
import { AdminConsole } from "@/components/admin/AdminConsole";
import { AdminNav } from "@/components/admin/AdminNav";
import { Spinner } from "@/components/admin/primitives";

export const metadata: Metadata = {
  title: "Admin",
  robots: { index: false, follow: false },
};

/**
 * Private repository management console. All data and authorisation live in
 * the backend (reached via /api/backend); this page renders nothing private
 * until the backend confirms an allowlisted session.
 */
export default function AdminPage() {
  return (
    <>
      <PageHeader
        eyebrow="Private"
        title="Repository console"
        intro="Connect GitHub, import repositories and inspect what each one is actually built from."
      />
      <section aria-label="Console" className="py-16 sm:py-20">
        <Container>
          <AdminNav />
          <Suspense fallback={<Spinner />}>
            <AdminConsole />
          </Suspense>
        </Container>
      </section>
    </>
  );
}
