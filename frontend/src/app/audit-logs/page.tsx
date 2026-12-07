"use client";
import React, { useEffect, useState } from "react";
import { AppShell } from "@/components/layout/AppShell";
import { Card, ErrorBanner, PageHeader } from "@/components/ui/primitives";
import { apiFetch } from "@/lib/api";

export default function AuditLogsPage() {
  const [items, setItems] = useState<any[]>([]);
  const [error, setError] = useState("");

  useEffect(() => {
    apiFetch("/api/settings/audit-logs")
      .then((r) => setItems(r.items || []))
      .catch((e) => setError(e.message));
  }, []);

  return (
    <AppShell>
      <PageHeader
        title="Audit Logs"
        subtitle="Immutable record of administrative, security, integration, and data actions."
        breadcrumbs={[{ label: "Diagnostics & Governance" }, { label: "Audit Logs" }]}
      />
      {error && <div className="mb-4"><ErrorBanner message={error} /></div>}

      <Card title={`Audit Events (${items.length})`}>
        <div className="overflow-x-auto">
          <table className="w-full text-xs text-left">
            <thead><tr className="border-b border-subtle text-ink-muted"><th className="py-2">Time</th><th>Actor</th><th>Action</th><th>Resource</th></tr></thead>
            <tbody>
              {items.map((a) => (
                <tr key={a.id} className="border-b border-subtle">
                  <td className="py-2.5 text-ink-muted">{a.created_at}</td>
                  <td className="font-medium text-ink-primary">{a.actor_email}</td>
                  <td className="text-ink-secondary">{a.action}</td>
                  <td className="text-ink-muted">{a.resource_type} {a.resource_id}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </AppShell>
  );
}
