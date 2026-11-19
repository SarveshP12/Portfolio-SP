"use client";

import { RefreshCw } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { buttonStyles } from "@/components/ui/Button";
import { adminApi, formatDate } from "@/lib/admin/api";
import type { WebhookDelivery } from "@/types/admin";
import { ErrorNote, Panel, Spinner, StatusBadge } from "./primitives";

/**
 * Recent GitHub webhook deliveries and their outcome. A failed delivery is retried by using
 * "Redeliver" on the GitHub App's Advanced tab: the backend processes a failed id again.
 */
export function WebhookDeliveries() {
  const [rows, setRows] = useState<WebhookDelivery[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setRows((await adminApi.webhookDeliveries(50)).deliveries);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load webhook deliveries.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    adminApi.webhookDeliveries(50).then(
      (r) => setRows(r.deliveries),
      (err: unknown) => setError(err instanceof Error ? err.message : "Could not load webhook deliveries."),
    );
  }, []);

  const failed = rows?.filter((r) => r.failed).length ?? 0;

  return (
    <Panel
      eyebrow="Webhooks"
      title="Recent deliveries"
      actions={
        <button
          type="button"
          onClick={() => void load()}
          disabled={loading}
          className={buttonStyles({ variant: "ghost", size: "sm", disabled: loading })}
        >
          <RefreshCw aria-hidden className="size-3.5" /> Reload
        </button>
      }
    >
      {error && <ErrorNote>{error}</ErrorNote>}
      {rows === null && !error && <Spinner label="Loading deliveries" />}
      {rows !== null && rows.length === 0 && (
        <p className="text-sm text-foreground-secondary">
          No deliveries received yet. Check the webhook URL and secret on the GitHub App.
        </p>
      )}
      {rows !== null && rows.length > 0 && (
        <>
          <p className="mb-3 text-sm text-foreground-secondary">
            {failed > 0
              ? `${failed} of the last ${rows.length} deliveries failed. Use “Redeliver” on the GitHub App's Advanced tab to retry them.`
              : `The last ${rows.length} deliveries were processed.`}
          </p>
          <ul className="divide-y divide-border rounded-xl border border-border" aria-label="Webhook deliveries">
            {rows.map((r) => (
              <li key={r.delivery_id} className="flex flex-wrap items-start justify-between gap-3 px-4 py-3">
                <div className="min-w-0">
                  <p className="text-sm text-foreground">
                    <span className="font-mono">{r.event}</span>
                    {r.action && <span className="text-foreground-secondary"> · {r.action}</span>}
                    {r.repository && <span className="text-foreground-secondary"> · {r.repository}</span>}
                  </p>
                  <p className="mt-0.5 break-words text-xs text-foreground-secondary">
                    {formatDate(r.received_at)} · {r.outcome ?? "processing"}
                  </p>
                </div>
                <StatusBadge status={r.failed ? "failed" : r.outcome ? "succeeded" : "running"} label={r.failed ? "failed" : r.outcome ? "ok" : "processing"} />
              </li>
            ))}
          </ul>
        </>
      )}
    </Panel>
  );
}
