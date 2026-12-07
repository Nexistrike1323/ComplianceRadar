"use client";
import React, { useEffect, useState } from "react";
import { AppShell } from "@/components/layout/AppShell";
import { Badge, Button, Card, LoadingState, PageHeader } from "@/components/ui/primitives";
import { apiFetch } from "@/lib/api";

export default function SystemHealthPage() {
  const [health, setHealth] = useState<any>(null);

  const load = () => {
    apiFetch("/api/diagnostics/health").then(setHealth);
  };

  useEffect(() => {
    load();
  }, []);

  if (!health) return <AppShell><LoadingState /></AppShell>;

  return (
    <AppShell>
      <PageHeader
        title="System Health"
        subtitle="Real-time status of Backend, Database, Valkey, Ollama, Integrations, and Host Resources."
        breadcrumbs={[{ label: "Command Center" }, { label: "System Health" }]}
        actions={<Button size="sm" onClick={load}>Re-check Health</Button>}
      />

      <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mb-6">
        {Object.entries(health.components || {}).map(([name, info]: [string, any]) => (
          <Card
            key={name}
            title={name.toUpperCase()}
            action={
              <Badge variant={info.status === "healthy" || info.status === "connected" ? "success" : "warning"}>
                {info.status}
              </Badge>
            }
          >
            <pre className="text-xs text-ink-secondary whitespace-pre-wrap">{JSON.stringify(info, null, 2)}</pre>
          </Card>
        ))}
      </div>

      <Card title="Host Resources">
        <div className="text-xs space-y-1.5 text-ink-secondary">
          <div>Disk Free: <strong className="text-ink-primary">{health.resources?.disk_free_gb} GB</strong> / {health.resources?.disk_total_gb} GB</div>
          <div>CPU Load (1m): <strong className="text-ink-primary">{health.resources?.cpu_load_1m ?? "N/A"}</strong></div>
          <div>Application Version: <strong className="text-ink-primary">{health.version}</strong></div>
        </div>
      </Card>
    </AppShell>
  );
}
