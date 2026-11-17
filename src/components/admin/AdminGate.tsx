"use client";

import Link from "next/link";
import { useEffect, useState, type ReactNode } from "react";
import { buttonStyles } from "@/components/ui/Button";
import { ApiError, adminApi } from "@/lib/admin/api";
import { ErrorNote, Spinner } from "./primitives";

/** Renders children only once the backend confirms a signed-in session. */
export function AdminGate({ children }: { children: ReactNode }) {
  const [state, setState] = useState<"loading" | "ok" | "signed-out" | string>("loading");

  useEffect(() => {
    adminApi.me().then(
      () => setState("ok"),
      (err) => setState(err instanceof ApiError && err.status === 401 ? "signed-out" : err instanceof Error ? err.message : "Backend unavailable."),
    );
  }, []);

  if (state === "loading") return <Spinner label="Checking session" />;
  if (state === "ok") return <>{children}</>;
  if (state === "signed-out") {
    return (
      <Link href="/admin" className={buttonStyles({ variant: "primary" })}>
        Sign in on the console
      </Link>
    );
  }
  return <ErrorNote title="Backend unavailable">{state}</ErrorNote>;
}
