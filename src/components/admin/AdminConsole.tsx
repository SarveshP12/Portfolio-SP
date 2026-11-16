"use client";

import { useCallback, useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import { buttonStyles } from "@/components/ui/Button";
import { PlaceholderNote } from "@/components/ui/PlaceholderNote";
import { ApiError, adminApi, formatDate, GITHUB_LOGIN_URL, SIGN_IN_ERRORS } from "@/lib/admin/api";
import type { Me } from "@/types/admin";
import { ErrorNote, Panel, Spinner, StatusBadge } from "./primitives";
import { RepositoryDiscovery } from "./RepositoryDiscovery";
import { RepositoryTable } from "./RepositoryTable";

type State =
  | { kind: "loading" }
  | { kind: "signed-out" }
  | { kind: "unavailable"; message: string }
  | { kind: "ready"; me: Me };

export function AdminConsole() {
  const params = useSearchParams();
  const signInError = params.get("error");
  const [state, setState] = useState<State>({ kind: "loading" });
  const [busy, setBusy] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);
  const [refreshKey, setRefreshKey] = useState(0);

  const load = useCallback(async () => {
    try {
      setState({ kind: "ready", me: await adminApi.me() });
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) setState({ kind: "signed-out" });
      else setState({ kind: "unavailable", message: err instanceof Error ? err.message : "Backend unavailable." });
    }
  }, []);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- initial fetch on mount
    void load();
  }, [load]);

  if (state.kind === "loading") return <Spinner label="Checking session" />;

  if (state.kind === "unavailable") {
    return (
      <ErrorNote title="Backend unavailable">
        {state.message} Start the API with <code className="font-mono">uvicorn app.main:app</code> in{" "}
        <code className="font-mono">backend/</code> and set <code className="font-mono">BACKEND_URL</code>.
      </ErrorNote>
    );
  }

  if (state.kind === "signed-out") {
    return (
      <div className="max-w-xl space-y-5">
        {signInError && <ErrorNote title="Sign-in failed">{SIGN_IN_ERRORS[signInError] ?? "Sign-in failed."}</ErrorNote>}
        <PlaceholderNote label="Private" title="Sign in with GitHub">
          Access is limited to allowlisted GitHub accounts. Signing in as an admin also connects GitHub with read-only
          repository access; the token is encrypted on the server and never sent to this page.
        </PlaceholderNote>
        <a href={GITHUB_LOGIN_URL} className={buttonStyles({ variant: "primary" })}>
          Continue with GitHub
        </a>
      </div>
    );
  }

  const { me } = state;
  const integration = me.integration;
  const isAdmin = me.role === "admin";
  const connected = integration?.status === "active" || integration?.status === "error";

  async function run(action: () => Promise<unknown>, after?: () => void) {
    setBusy(true);
    setActionError(null);
    try {
      await action();
      after?.();
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Action failed.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-8">
      <Panel
        eyebrow="Integration"
        title="GitHub connection"
        actions={
          <>
            {isAdmin && connected && (
              <button
                type="button"
                disabled={busy}
                className={buttonStyles({ variant: "secondary", size: "sm" })}
                onClick={() => {
                  if (!window.confirm("Disconnect GitHub? Stored credentials are deleted and the grant is revoked on GitHub. Imported data is kept.")) return;
                  void run(() => adminApi.disconnect(), () => setState({ kind: "signed-out" }));
                }}
              >
                Disconnect
              </button>
            )}
            {isAdmin && !connected && (
              <a href={GITHUB_LOGIN_URL} className={buttonStyles({ variant: "primary", size: "sm" })}>
                Connect GitHub
              </a>
            )}
            <button
              type="button"
              disabled={busy}
              className={buttonStyles({ variant: "ghost", size: "sm" })}
              onClick={() => void run(() => adminApi.logout(), () => setState({ kind: "signed-out" }))}
            >
              Sign out
            </button>
          </>
        }
      >
        <div className="flex flex-wrap items-center gap-3 text-sm text-foreground-secondary">
          <span>
            Signed in as <span className="text-foreground">@{me.user.github_login}</span>
          </span>
          <StatusBadge status={me.role === "admin" ? "active" : "never"} label={me.role} />
          {integration ? (
            <>
              <StatusBadge status={integration.status} label={`GitHub ${integration.status}`} />
              <span>Connected {formatDate(integration.connected_at)}</span>
              {integration.token_expires_at && <span>Token refreshes automatically</span>}
            </>
          ) : (
            <span>{isAdmin ? "GitHub not connected." : "Viewer access — read only."}</span>
          )}
        </div>
        {integration?.last_error && (
          <ErrorNote title="Integration error" className="mt-4">
            {integration.last_error} <span className="text-foreground-secondary/80">({formatDate(integration.last_error_at)})</span>
          </ErrorNote>
        )}
        {actionError && <ErrorNote className="mt-4">{actionError}</ErrorNote>}
      </Panel>

      <RepositoryTable isAdmin={isAdmin} refreshKey={refreshKey} />

      {isAdmin && connected && <RepositoryDiscovery onImported={() => setRefreshKey((k) => k + 1)} />}
    </div>
  );
}
