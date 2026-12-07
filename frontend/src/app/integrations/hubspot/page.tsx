"use client";
import React, { useEffect, useState } from "react";
import { AppShell } from "@/components/layout/AppShell";
import { Badge, Button, Card, inputClass, PageHeader } from "@/components/ui/primitives";
import { apiFetch } from "@/lib/api";

export default function HubSpotPage() {
  const [cfg, setCfg] = useState<any>(null);
  const [history, setHistory] = useState<any[]>([]);
  const [apiKey, setApiKey] = useState("");
  const [dryRun, setDryRun] = useState(true);
  const [testResult, setTestResult] = useState<any>(null);

  const load = () => {
    apiFetch("/api/integrations").then((r) => {
      const hs = (r.items || []).find((i: any) => i.provider === "hubspot");
      setCfg(hs);
      if (hs?.config) setDryRun(Boolean(hs.config.dry_run ?? true));
    });
    apiFetch("/api/integrations/hubspot/history").then((r) => setHistory(r.items || []));
  };

  useEffect(() => {
    load();
  }, []);

  const save = async () => {
    await apiFetch("/api/integrations/hubspot", {
      method: "PUT",
      body: JSON.stringify({ is_enabled: true, secret: apiKey || undefined, config: { dry_run: dryRun } }),
    });
    setApiKey("");
    load();
  };

  const testConn = async () => {
    const res = await apiFetch("/api/integrations/hubspot/test", { method: "POST" });
    setTestResult(res);
    load();
  };

  return (
    <AppShell>
      <PageHeader
        title="HubSpot CRM Integration"
        subtitle="Configure HubSpot v3 credentials (encrypted at rest), dry-run mode, and inspect sync history."
        breadcrumbs={[{ label: "Integrations" }, { label: "HubSpot CRM" }]}
      />

      <Card title="Configuration" className="mb-6" action={<Badge variant={cfg?.status === "connected" ? "success" : "neutral"}>{cfg?.status || "disconnected"}</Badge>}>
        <div className="space-y-3 text-xs">
          <div className="text-ink-secondary">Stored Credential: <code className="text-ink-primary">{cfg?.masked_secret || "Not configured"}</code></div>
          <input type="password" placeholder="Enter new HUBSPOT_SERVICE_KEY (leave blank to keep)" value={apiKey} onChange={(e) => setApiKey(e.target.value)} className={inputClass} />
          <label className="flex items-center gap-2 text-ink-primary">
            <input type="checkbox" checked={dryRun} onChange={(e) => setDryRun(e.target.checked)} />
            <span>Enable Dry-Run Mode (validates payloads without mutating HubSpot)</span>
          </label>
          <div className="flex gap-2">
            <Button onClick={save}>Save Configuration</Button>
            <Button variant="secondary" onClick={testConn}>Test Connection</Button>
          </div>
          {testResult && <pre className="p-3 bg-elevated border border-subtle rounded-xl text-ink-primary">{JSON.stringify(testResult, null, 2)}</pre>}
        </div>
      </Card>

      <Card title={`Sync History (${history.length})`}>
        <div className="overflow-x-auto">
          <table className="w-full text-xs text-left">
            <thead><tr className="border-b border-subtle text-ink-muted"><th className="py-2">Company</th><th>Mode</th><th>Status</th><th>Retries</th><th>Synced At</th></tr></thead>
            <tbody>
              {history.map((h) => (
                <tr key={h.id} className="border-b border-subtle">
                  <td className="py-2.5 font-medium text-ink-primary">{h.company_name}</td>
                  <td className="text-ink-secondary">{h.dry_run ? "Dry Run" : "Live"}</td>
                  <td><Badge variant={h.status === "synced" || h.status === "dry_run_ok" ? "success" : "danger"}>{h.status}</Badge></td>
                  <td className="text-ink-secondary">{h.retry_count}</td>
                  <td className="text-ink-muted">{h.synced_at}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </AppShell>
  );
}
