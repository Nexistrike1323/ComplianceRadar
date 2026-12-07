"use client";
import React, { useEffect, useState } from "react";
import { AppShell } from "@/components/layout/AppShell";
import { Badge, Button, Card, inputClass, PageHeader } from "@/components/ui/primitives";
import { apiFetch } from "@/lib/api";

export default function SlackPage() {
  const [cfg, setCfg] = useState<any>(null);
  const [history, setHistory] = useState<any[]>([]);
  const [webhook, setWebhook] = useState("");
  const [threshold, setThreshold] = useState(75);
  const [cooldown, setCooldown] = useState(60);
  const [testResult, setTestResult] = useState<any>(null);

  const load = () => {
    apiFetch("/api/integrations").then((r) => {
      const sl = (r.items || []).find((i: any) => i.provider === "slack");
      setCfg(sl);
      if (sl?.config) {
        setThreshold(sl.config.hot_threshold ?? 75);
        setCooldown(sl.config.cooldown_minutes ?? 60);
      }
    });
    apiFetch("/api/integrations/slack/history").then((r) => setHistory(r.items || []));
  };

  useEffect(() => {
    load();
  }, []);

  const save = async () => {
    await apiFetch("/api/integrations/slack", {
      method: "PUT",
      body: JSON.stringify({ is_enabled: true, secret: webhook || undefined, config: { hot_threshold: threshold, cooldown_minutes: cooldown } }),
    });
    setWebhook("");
    load();
  };

  const sendTest = async () => {
    const res = await apiFetch("/api/integrations/slack/test", { method: "POST", body: JSON.stringify({}) });
    setTestResult(res);
    load();
  };

  return (
    <AppShell>
      <PageHeader
        title="Slack Alerting"
        subtitle="Configure Slack incoming webhooks, hot account thresholds, and cooldown windows."
        breadcrumbs={[{ label: "Integrations" }, { label: "Slack Alerting" }]}
      />

      <Card title="Slack Webhook Configuration" className="mb-6" action={<Badge variant={cfg?.status === "configured" ? "success" : "neutral"}>{cfg?.status || "disconnected"}</Badge>}>
        <div className="space-y-3 text-xs">
          <div className="text-ink-secondary">Stored Webhook: <code className="text-ink-primary">{cfg?.masked_secret || "Not configured"}</code></div>
          <input type="password" placeholder="https://hooks.slack.com/services/..." value={webhook} onChange={(e) => setWebhook(e.target.value)} className={inputClass} />
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-ink-muted mb-1">Hot Score Threshold</label>
              <input type="number" value={threshold} onChange={(e) => setThreshold(Number(e.target.value))} className={inputClass} />
            </div>
            <div>
              <label className="block text-ink-muted mb-1">Cooldown (minutes)</label>
              <input type="number" value={cooldown} onChange={(e) => setCooldown(Number(e.target.value))} className={inputClass} />
            </div>
          </div>
          <div className="flex gap-2">
            <Button onClick={save}>Save Settings</Button>
            <Button variant="secondary" onClick={sendTest}>Send Test Alert</Button>
          </div>
          {testResult && <pre className="p-3 bg-elevated border border-subtle rounded-xl text-ink-primary">{JSON.stringify(testResult, null, 2)}</pre>}
        </div>
      </Card>

      <Card title={`Alert History (${history.length})`}>
        <div className="space-y-2 text-xs">
          {history.map((a) => (
            <div key={a.id} className="p-3 rounded-xl border border-subtle flex justify-between items-center">
              <span className="text-ink-primary"><strong>{a.alert_type}</strong> — {a.message_preview}</span>
              <Badge variant={a.status === "sent" ? "success" : "danger"}>{a.status}</Badge>
            </div>
          ))}
        </div>
      </Card>
    </AppShell>
  );
}
