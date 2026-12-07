"use client";
import React, { useEffect, useState } from "react";
import { AppShell } from "@/components/layout/AppShell";
import { Badge, Button, Card, ErrorBanner, inputClass, PageHeader } from "@/components/ui/primitives";
import { apiFetch } from "@/lib/api";

export default function SettingsPage() {
  const [weights, setWeights] = useState<any>({});
  const [ollamaModel, setOllamaModel] = useState("qwen2.5:3b");
  const [ollamaUrl, setOllamaUrl] = useState("http://localhost:11434");
  const [backups, setBackups] = useState<any[]>([]);
  const [sources, setSources] = useState<any[]>([]);
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");

  const load = () => {
    apiFetch("/api/scoring/weights").then((r) => setWeights(r.weights || {}));
    apiFetch("/api/ai/config").then((r) => {
      setOllamaModel(r.ollama_model || "qwen2.5:3b");
      setOllamaUrl(r.ollama_base_url || "http://localhost:11434");
    });
    apiFetch("/api/settings/backups").then((r) => setBackups(r.items || []));
    apiFetch("/api/integrations/sources").then((r) => setSources(r.items || []));
  };

  useEffect(() => {
    load();
  }, []);

  const saveWeights = async () => {
    setErr("");
    await apiFetch("/api/scoring/weights", { method: "PUT", body: JSON.stringify({ weights }) });
    setMsg("Scoring weights updated.");
  };

  const saveAI = async () => {
    setErr("");
    await apiFetch("/api/integrations/ollama", {
      method: "PUT",
      body: JSON.stringify({ is_enabled: true, config: { base_url: ollamaUrl, model: ollamaModel, active_provider: "ollama" } }),
    });
    setMsg("AI settings saved.");
  };

  const createBackup = async () => {
    const res = await apiFetch("/api/settings/backup", { method: "POST" });
    setMsg(`Backup created: ${res.filename}`);
    load();
  };

  const restoreBackup = async (filename: string) => {
    await apiFetch("/api/settings/restore", { method: "POST", body: JSON.stringify({ filename }) });
    setMsg(`Backup restored: ${filename}`);
  };

  const exportJson = async () => {
    const data = await apiFetch("/api/settings/export");
    const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "complianceradar_export.json";
    a.click();
  };

  const toggleSource = async (id: string, currentEnabled: boolean) => {
    await apiFetch(`/api/integrations/sources/${id}`, {
      method: "PATCH",
      body: JSON.stringify({ is_enabled: !currentEnabled }),
    });
    load();
  };

  const seedDemo = async () => {
    await apiFetch("/api/settings/demo/seed", { method: "POST" });
    setMsg("Demo Mode accounts loaded.");
  };

  const resetDemo = async () => {
    await apiFetch("/api/settings/demo/reset", { method: "POST" });
    setMsg("Demo Mode accounts removed.");
  };

  return (
    <AppShell>
      <PageHeader
        title="Settings Center"
        subtitle="Configure AI models, deterministic scoring weights, data sources, backups, and Demo Mode."
        breadcrumbs={[{ label: "Diagnostics & Governance" }, { label: "Settings Center" }]}
      />

      {msg && <div className="mb-4 p-3 rounded-xl bg-emerald-500/10 border border-emerald-500/25 text-xs text-emerald-600 dark:text-emerald-400">{msg}</div>}
      {err && <div className="mb-4"><ErrorBanner message={err} /></div>}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5 mb-6">
        <Card title="AI Model Configuration (Ollama)">
          <div className="space-y-3 text-xs">
            <input value={ollamaUrl} onChange={(e) => setOllamaUrl(e.target.value)} className={inputClass} placeholder="Ollama URL" />
            <input value={ollamaModel} onChange={(e) => setOllamaModel(e.target.value)} className={inputClass} placeholder="Ollama Model" />
            <Button onClick={saveAI}>Save AI Settings</Button>
          </div>
        </Card>

        <Card title="GTM Scoring Weights">
          <div className="grid grid-cols-2 gap-2.5 text-xs mb-3">
            {Object.entries(weights).map(([k, v]) => (
              <div key={k}>
                <label className="block text-ink-muted mb-1">{k}</label>
                <input
                  type="number"
                  value={Number(v)}
                  onChange={(e) => setWeights({ ...weights, [k]: Number(e.target.value) })}
                  className={inputClass}
                />
              </div>
            ))}
          </div>
          <Button onClick={saveWeights}>Save Scoring Weights</Button>
        </Card>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <Card title="Database Backups, Export & Demo Mode">
          <div className="flex flex-wrap gap-2 mb-4">
            <Button size="sm" onClick={createBackup}>Create Backup</Button>
            <Button size="sm" variant="secondary" onClick={exportJson}>Export JSON</Button>
            <Button size="sm" variant="secondary" onClick={seedDemo}>Load Demo Data</Button>
            <Button size="sm" variant="danger" onClick={resetDemo}>Reset Demo Data</Button>
          </div>
          <div className="space-y-1.5 text-xs">
            {backups.map((b) => (
              <div key={b.filename} className="p-2.5 rounded-xl border border-subtle flex justify-between items-center">
                <div>
                  <div className="font-medium text-ink-primary">{b.filename}</div>
                  <div className="text-ink-muted">{b.size_bytes} bytes</div>
                </div>
                <Button size="sm" variant="secondary" onClick={() => restoreBackup(b.filename)}>Restore</Button>
              </div>
            ))}
          </div>
        </Card>

        <Card title="Public Data Source Registry">
          <div className="space-y-2 text-xs">
            {sources.map((s) => (
              <div key={s.id} className="p-2.5 rounded-xl border border-subtle flex justify-between items-center">
                <div>
                  <div className="font-medium text-ink-primary">{s.name}</div>
                  <div className="text-ink-muted">{s.adapter_type} • Weight: {s.credibility_weight}</div>
                </div>
                <div className="flex items-center gap-2">
                  <Badge variant={s.is_enabled ? "success" : "neutral"}>{s.is_enabled ? "Enabled" : "Paused"}</Badge>
                  <Button size="sm" variant="secondary" onClick={() => toggleSource(s.id, Boolean(s.is_enabled))}>
                    {s.is_enabled ? "Disable" : "Enable"}
                  </Button>
                </div>
              </div>
            ))}
          </div>
        </Card>
      </div>
    </AppShell>
  );
}
