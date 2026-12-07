"use client";
import React, { useEffect, useState } from "react";
import { AppShell } from "@/components/layout/AppShell";
import { Badge, Button, Card, PageHeader } from "@/components/ui/primitives";
import { apiFetch } from "@/lib/api";

export default function DebuggerPage() {
  const [tab, setTab] = useState<"root" | "logs" | "api" | "ai">("root");
  const [rootCauses, setRootCauses] = useState<any[]>([]);
  const [logs, setLogs] = useState<any[]>([]);
  const [apiEvents, setApiEvents] = useState<any[]>([]);
  const [aiEvents, setAiEvents] = useState<any[]>([]);
  const [search, setSearch] = useState("");

  const load = () => {
    apiFetch("/api/diagnostics/root-cause").then((r) => setRootCauses(r.items || []));
    apiFetch(`/api/diagnostics/logs${search ? `?search=${encodeURIComponent(search)}` : ""}`).then((r) =>
      setLogs([...(r.db_logs || []), ...(r.stream_logs || [])])
    );
    apiFetch("/api/diagnostics/api-events").then((r) => setApiEvents(r.items || []));
    apiFetch("/api/diagnostics/ai-events").then((r) => setAiEvents(r.items || []));
  };

  useEffect(() => {
    load();
  }, []);

  const downloadReport = async () => {
    const report = await apiFetch("/api/diagnostics/report");
    const blob = new Blob([JSON.stringify(report, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "complianceradar_diagnostic_report.json";
    a.click();
  };

  return (
    <AppShell>
      <PageHeader
        title="System Debugger & Diagnostics Center"
        subtitle="Inspect centralized logs, API calls, AI inference traces, and structured 6-part root-cause diagnoses."
        breadcrumbs={[{ label: "Diagnostics & Governance" }, { label: "System Debugger" }]}
        actions={<Button variant="secondary" onClick={downloadReport}>Download Sanitized Report</Button>}
      />

      <div className="flex flex-wrap gap-2 mb-5">
        {[
          { id: "root", label: "Root-Cause Assistant" },
          { id: "logs", label: "Centralized Logs" },
          { id: "api", label: "API Debugger" },
          { id: "ai", label: "AI Debugger" },
        ].map((t) => (
          <Button
            key={t.id}
            size="sm"
            variant={tab === t.id ? "primary" : "secondary"}
            onClick={() => setTab(t.id as any)}
          >
            {t.label}
          </Button>
        ))}
      </div>

      {tab === "root" && (
        <Card title={`Root-Cause Diagnoses (${rootCauses.length})`}>
          {rootCauses.length === 0 ? (
            <p className="text-xs text-ink-muted">No active failure diagnoses detected.</p>
          ) : (
            <div className="space-y-3 text-xs">
              {rootCauses.map((rc) => (
                <div key={rc.id} className="p-4 rounded-xl border border-red-500/25 bg-red-500/5 space-y-1">
                  <div className="font-semibold text-red-600 dark:text-red-400">1. What failed: {rc.what_failed}</div>
                  <div className="text-ink-primary"><strong>2. Where:</strong> {rc.where_failed}</div>
                  <div className="text-ink-primary"><strong>3. Why:</strong> {rc.why_failed}</div>
                  <div className="text-ink-secondary"><strong>4. Evidence:</strong> {rc.evidence_text}</div>
                  <div className="text-ink-primary"><strong>5. Recommended Action:</strong> {rc.recommended_action}</div>
                  <div className="text-ink-secondary"><strong>6. Safe to Retry:</strong> {rc.safe_to_retry ? "Yes" : "No"}</div>
                </div>
              ))}
            </div>
          )}
        </Card>
      )}

      {tab === "logs" && (
        <Card
          title="Centralized Logs"
          action={
            <div className="flex gap-2">
              <input
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Filter logs..."
                className="px-2.5 py-1 border border-subtle rounded-lg text-xs bg-surface text-ink-primary"
              />
              <Button size="sm" variant="secondary" onClick={load}>Filter</Button>
            </div>
          }
        >
          <div className="space-y-1.5 max-h-96 overflow-y-auto font-mono text-[11px]">
            {logs.map((l, i) => (
              <div key={i} className="p-2.5 rounded-lg bg-elevated border border-subtle text-ink-primary">
                <Badge variant={l.level === "ERROR" || l.level === "CRITICAL" ? "danger" : "neutral"}>{l.level}</Badge>{" "}
                <span className="text-ink-muted">[{l.timestamp || l.created_at}]</span>{" "}
                <span className="font-semibold">{l.module}</span>: {l.message}
              </div>
            ))}
          </div>
        </Card>
      )}

      {tab === "api" && (
        <Card title="API Debugger (Secrets Redacted)">
          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left">
              <thead><tr className="border-b border-subtle text-ink-muted"><th className="py-2">Method</th><th>Endpoint</th><th>Status</th><th>Duration</th><th>Time</th></tr></thead>
              <tbody>
                {apiEvents.map((e, i) => (
                  <tr key={i} className="border-b border-subtle">
                    <td className="py-2 font-mono text-ink-primary">{e.method}</td>
                    <td className="font-mono text-ink-secondary">{e.endpoint}</td>
                    <td><Badge variant={e.status_code < 400 ? "success" : "danger"}>{e.status_code}</Badge></td>
                    <td className="text-ink-secondary">{e.duration_ms ?? "-"} ms</td>
                    <td className="text-ink-muted">{e.timestamp}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}

      {tab === "ai" && (
        <Card title="AI Inference Debugger">
          <div className="space-y-2 text-xs">
            {aiEvents.map((e, i) => (
              <div key={i} className="p-3 rounded-xl border border-subtle flex justify-between text-ink-primary">
                <span>Model: <strong>{e.model}</strong> ({e.provider}) • Refs: {e.evidence_refs}</span>
                <span className="text-ink-secondary">{e.inference_ms}ms • {e.validation_error || "Valid JSON"}</span>
              </div>
            ))}
          </div>
        </Card>
      )}
    </AppShell>
  );
}
