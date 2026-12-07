"use client";
import React, { useEffect, useState } from "react";
import { AppShell } from "@/components/layout/AppShell";
import { Badge, Button, Card, ErrorBanner, inputClass, PageHeader } from "@/components/ui/primitives";
import { apiFetch } from "@/lib/api";

export default function AIResearchPage() {
  const [briefs, setBriefs] = useState<any[]>([]);
  const [companies, setCompanies] = useState<any[]>([]);
  const [companyId, setCompanyId] = useState("");
  const [aiConfig, setAiConfig] = useState<any>(null);
  const [ollamaTest, setOllamaTest] = useState<any>(null);
  const [error, setError] = useState("");

  const load = () => {
    apiFetch("/api/ai/briefs").then((r) => setBriefs(r.items || []));
    apiFetch("/api/ai/config").then(setAiConfig);
    apiFetch("/api/companies").then((r) => {
      setCompanies(r.items || []);
      if (r.items?.length && !companyId) setCompanyId(r.items[0].id);
    });
  };

  useEffect(() => {
    load();
  }, []);

  const runResearch = async () => {
    if (!companyId) return;
    setError("");
    try {
      await apiFetch(`/api/ai/research/${companyId}`, { method: "POST" });
      load();
    } catch (e: any) {
      setError(e.message);
    }
  };

  const testOllama = async () => {
    const res = await apiFetch("/api/ai/test-ollama", { method: "POST" });
    setOllamaTest(res);
  };

  return (
    <AppShell>
      <PageHeader
        title="AI Research Center"
        subtitle={`Evidence-grounded account research powered by local Ollama (${aiConfig?.ollama_model || "qwen2.5:3b"}).`}
        breadcrumbs={[{ label: "GTM Intelligence" }, { label: "AI Research Center" }]}
        actions={<Button variant="secondary" size="sm" onClick={testOllama}>Test Ollama Connection</Button>}
      />

      {error && <div className="mb-4"><ErrorBanner message={error} /></div>}
      {ollamaTest && (
        <div className="mb-4 p-3.5 rounded-xl bg-elevated border border-subtle text-xs text-ink-primary">
          Ollama Status: <strong>{ollamaTest.status}</strong>{" "}
          {ollamaTest.error ? `— ${ollamaTest.error}` : `(Models: ${(ollamaTest.models || []).join(", ")})`}
        </div>
      )}

      <Card title="Generate Account Research Brief" className="mb-6">
        <div className="flex flex-col sm:flex-row gap-2.5">
          <select value={companyId} onChange={(e) => setCompanyId(e.target.value)} className={`${inputClass} flex-1`}>
            {companies.map((c) => <option key={c.id} value={c.id}>{c.name} ({c.normalized_domain})</option>)}
          </select>
          <Button onClick={runResearch}>Generate Brief</Button>
        </div>
      </Card>

      <div className="space-y-4">
        {briefs.map((b) => (
          <Card
            key={b.id}
            title={`${b.company_name} (${b.normalized_domain})`}
            subtitle={`Provider: ${b.provider} • Model: ${b.model_name} • Confidence: ${b.confidence}`}
            action={b.is_demo ? <Badge variant="demo">DEMO</Badge> : undefined}
          >
            <p className="text-sm text-ink-primary mb-3 leading-relaxed">{b.summary}</p>
            <div className="p-3 rounded-xl bg-accent-soft border border-accent/20 text-xs text-ink-primary mb-2">
              <strong>Recommended Next Action:</strong> {b.recommended_next_action}
            </div>
            <div className="text-xs text-ink-muted">
              Cited Evidence IDs: {(JSON.parse(b.evidence_ids_json || "[]") as string[]).join(", ") || "None"}
            </div>
          </Card>
        ))}
      </div>
    </AppShell>
  );
}
