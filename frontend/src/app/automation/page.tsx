"use client";
import React, { useEffect, useState } from "react";
import { AppShell } from "@/components/layout/AppShell";
import { Badge, Button, Card, ErrorBanner, inputClass, PageHeader } from "@/components/ui/primitives";
import { apiFetch } from "@/lib/api";

export default function AutomationPage() {
  const [runs, setRuns] = useState<any[]>([]);
  const [schedules, setSchedules] = useState<any[]>([]);
  const [selectedRun, setSelectedRun] = useState<any>(null);
  const [schedName, setSchedName] = useState("Daily GTM Sweep");
  const [interval, setIntervalMin] = useState(360);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState("");

  const load = () => {
    apiFetch("/api/automation/runs").then((r) => setRuns(r.items || []));
    apiFetch("/api/automation/schedules").then((r) => setSchedules(r.items || []));
  };

  useEffect(() => {
    load();
  }, []);

  const runNow = async () => {
    setRunning(true);
    setError("");
    try {
      const res = await apiFetch("/api/automation/run", {
        method: "POST",
        body: JSON.stringify({ skip_web_fetch: false }),
      });
      setSelectedRun(res);
      load();
    } catch (e: any) {
      setError(e.message);
    } finally {
      setRunning(false);
    }
  };

  const inspectRun = async (id: string) => {
    const res = await apiFetch(`/api/automation/runs/${id}`);
    setSelectedRun(res);
  };

  const cancelRun = async (id: string) => {
    await apiFetch(`/api/automation/runs/${id}/cancel`, { method: "POST" });
    inspectRun(id);
    load();
  };

  const retryStage = async (stageId: string, runId: string) => {
    await apiFetch(`/api/automation/stages/${stageId}/retry`, { method: "POST" });
    inspectRun(runId);
    load();
  };

  const createSchedule = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiFetch("/api/automation/schedules", {
      method: "POST",
      body: JSON.stringify({ name: schedName, interval_minutes: Number(interval) }),
    });
    load();
  };

  const toggleSchedule = async (id: string) => {
    await apiFetch(`/api/automation/schedules/${id}/toggle`, { method: "POST" });
    load();
  };

  return (
    <AppShell>
      <PageHeader
        title="Automation Center"
        subtitle="12-stage persistent GTM pipeline execution, stage-level retries, and background schedules."
        breadcrumbs={[{ label: "Integrations & Automation" }, { label: "Automation Center" }]}
        actions={
          <Button disabled={running} onClick={runNow}>
            {running ? "Running Pipeline..." : "Run Pipeline Now"}
          </Button>
        }
      />

      {error && <div className="mb-4"><ErrorBanner message={error} /></div>}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5 mb-6">
        <Card title="Scheduled Jobs">
          <form onSubmit={createSchedule} className="flex gap-2 mb-3">
            <input required value={schedName} onChange={(e) => setSchedName(e.target.value)} className={`${inputClass} flex-1`} />
            <input type="number" value={interval} onChange={(e) => setIntervalMin(Number(e.target.value))} className={`${inputClass} w-24`} />
            <Button type="submit" variant="secondary">Add</Button>
          </form>
          <div className="space-y-2 text-xs">
            {schedules.map((s) => (
              <div key={s.id} className="p-3 rounded-xl border border-subtle flex justify-between items-center">
                <div>
                  <div className="font-semibold text-ink-primary">{s.name}</div>
                  <div className="text-ink-muted">Every {s.interval_minutes} min • Next: {s.next_run_at || "Pending"}</div>
                </div>
                <Button variant="secondary" size="sm" onClick={() => toggleSchedule(s.id)}>
                  {s.is_paused ? "Resume" : "Pause"}
                </Button>
              </div>
            ))}
          </div>
        </Card>

        <Card title={`Execution History (${runs.length})`}>
          <div className="space-y-2 max-h-64 overflow-y-auto text-xs">
            {runs.map((r) => (
              <div key={r.id} onClick={() => inspectRun(r.id)} className="p-3 rounded-xl border border-subtle hover:bg-elevated cursor-pointer flex justify-between items-center transition-colors">
                <div>
                  <div className="font-medium text-ink-primary">{r.started_at} ({r.trigger_type})</div>
                  <div className="text-ink-muted">Corr ID: {r.correlation_id}</div>
                </div>
                <div className="flex items-center gap-2">
                  {r.status === "running" && (
                    <Button size="sm" variant="danger" onClick={(e) => { e.stopPropagation(); cancelRun(r.id); }}>
                      Cancel
                    </Button>
                  )}
                  <Badge variant={r.status === "completed" ? "success" : r.status === "failed" ? "danger" : "neutral"}>{r.status}</Badge>
                </div>
              </div>
            ))}
          </div>
        </Card>
      </div>

      {selectedRun && (
        <Card title={`Stage-Level Inspection — Run ${selectedRun.run.correlation_id}`}>
          <div className="space-y-2 text-xs">
            {(selectedRun.stages || []).map((st: any) => (
              <div key={st.id} className="p-3 rounded-xl border border-subtle flex flex-wrap justify-between items-center gap-2">
                <div>
                  <span className="font-semibold text-ink-primary">{st.stage_order}. {st.stage_name}</span>
                  <span className="text-ink-secondary ml-2">{st.output_summary || st.error_message || st.input_summary}</span>
                </div>
                <div className="flex items-center gap-2">
                  <span className="text-ink-muted">{st.duration_ms}ms</span>
                  {st.status === "failed" && (
                    <Button size="sm" variant="secondary" onClick={() => retryStage(st.id, selectedRun.run.id)}>
                      Retry Stage
                    </Button>
                  )}
                  <Badge variant={st.status === "completed" ? "success" : st.status === "failed" ? "danger" : "neutral"}>{st.status}</Badge>
                </div>
              </div>
            ))}
          </div>
        </Card>
      )}
    </AppShell>
  );
}
