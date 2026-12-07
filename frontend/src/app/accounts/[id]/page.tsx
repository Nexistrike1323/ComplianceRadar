"use client";
import React, { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import { AppShell } from "@/components/layout/AppShell";
import { Badge, Button, Card, ErrorBanner, LoadingState, PageHeader, tierVariant } from "@/components/ui/primitives";
import { apiFetch } from "@/lib/api";

export default function Account360Page() {
  const params = useParams<{ id: string }>();
  const [data, setData] = useState<any>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState("");
  const [crawlSummary, setCrawlSummary] = useState<any>(null);

  const load = () => {
    apiFetch(`/api/companies/${params.id}/360`)
      .then(setData)
      .catch((e) => setError(e.message));
  };

  useEffect(() => {
    if (params.id) load();
  }, [params.id]);

  const runAction = async (label: string, path: string) => {
    setBusy(label);
    setError("");
    try {
      const res = await apiFetch(path, { method: "POST" });
      if (path.includes("/enrich")) setCrawlSummary(res);
      load();
    } catch (e: any) {
      setError(e.message);
    } finally {
      setBusy("");
    }
  };

  if (error && !data) return <AppShell><ErrorBanner message={error} /></AppShell>;
  if (!data) return <AppShell><LoadingState label="Loading Account 360..." /></AppShell>;

  const c = data.company;
  const sc = data.score;
  const explanation = sc ? JSON.parse(sc.explanation_json || "{}") : {};
  const techStack = JSON.parse(c.tech_stack_json || "[]");
  const latestBrief = data.ai_briefs?.[0];

  return (
    <AppShell>
      <PageHeader
        title={c.name}
        subtitle={`${c.normalized_domain} • ${c.industry} • ${c.geography} • Size: ${c.employee_range}`}
        breadcrumbs={[{ label: "Account Explorer", href: "/accounts" }, { label: c.name }]}
        actions={
          <>
            {c.is_demo ? <Badge variant="demo">DEMO</Badge> : null}
            <Badge variant={tierVariant(sc?.priority_tier)}>{sc?.priority_tier || "Insufficient Data"}</Badge>
            <Button variant="secondary" size="sm" disabled={!!busy} onClick={() => runAction("Deep crawling subpages & job boards...", `/api/companies/${c.id}/enrich?deep_crawl=true`)}>Deep Enrich</Button>
            <Button variant="secondary" size="sm" disabled={!!busy} onClick={() => runAction("Crawling + SEC EDGAR...", `/api/companies/${c.id}/enrich?deep_crawl=true&include_sec_edgar=true`)}>+ SEC EDGAR</Button>
            <Button variant="secondary" size="sm" onClick={async () => {
              const r = await apiFetch(`/api/companies/${c.id}/brief-export`);
              const blob = new Blob([r.markdown], { type: "text/markdown" });
              const url = URL.createObjectURL(blob);
              const a = document.createElement("a");
              a.href = url;
              a.download = r.filename;
              a.click();
            }}>Export Brief (.md)</Button>
            <Button size="sm" disabled={!!busy} onClick={() => runAction("Scoring...", `/api/scoring/recalculate/${c.id}`)}>Recalculate Score</Button>
            <Button size="sm" disabled={!!busy} onClick={() => runAction("Researching...", `/api/ai/research/${c.id}`)}>Run AI Research</Button>
            <Button variant="secondary" size="sm" disabled={!!busy} onClick={() => runAction("Drafting...", `/api/ai/sales-assistant/${c.id}`)}>Sales Draft</Button>
            <Button variant="secondary" size="sm" disabled={!!busy} onClick={() => runAction("Syncing...", `/api/integrations/hubspot/sync/${c.id}`)}>Sync HubSpot</Button>
          </>
        }
      />

      {busy && <div className="mb-4 text-xs text-accent font-medium">{busy}</div>}
      {crawlSummary && (
        <div className="mb-4 p-3 rounded-xl bg-emerald-500/10 border border-emerald-500/25 text-xs text-emerald-700 dark:text-emerald-300">
          Crawl complete: <strong>{crawlSummary.pages_crawled}</strong> page(s) crawled, <strong>{crawlSummary.evidence_count}</strong> evidence doc(s), <strong>{crawlSummary.signals_detected}</strong> verified signal(s), <strong>{crawlSummary.contacts_extracted}</strong> contact(s) extracted.
        </div>
      )}
      {error && <div className="mb-4"><ErrorBanner message={error} /></div>}

      {data.data_quality_warnings?.length > 0 && (
        <div className="mb-5 p-3.5 rounded-xl bg-amber-500/10 border border-amber-500/25 text-xs text-amber-700 dark:text-amber-300">
          <strong>Data Quality Warnings:</strong> {data.data_quality_warnings.join(" • ")}
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5 mb-6">
        <Card title="GTM Intent Score Breakdown">
          <div className="text-3xl font-bold text-ink-primary mb-2">
            {sc?.gtm_intent_score ?? 0} <span className="text-sm font-normal text-ink-muted">/ 100</span>
          </div>
          <div className="text-xs text-ink-secondary space-y-1 mb-3">
            <div>Confidence: {sc?.confidence_score ?? 0}% • Freshness: {sc?.signal_freshness_score ?? 0}%</div>
            <div>Data Quality: {sc?.data_quality_score ?? 0}%</div>
          </div>
          <pre className="p-3 bg-elevated border border-subtle rounded-lg text-[11px] text-ink-primary overflow-auto max-h-48">
            {JSON.stringify(explanation, null, 2)}
          </pre>
        </Card>

        <Card title="AI Research Brief & Next Action" className="lg:col-span-2">
          {latestBrief ? (
            <div className="space-y-3 text-xs">
              <p className="text-sm text-ink-primary leading-relaxed">{latestBrief.summary}</p>
              <div className="p-3 rounded-xl bg-accent-soft border border-accent/20 text-ink-primary">
                <strong>Recommended Next Action:</strong> {latestBrief.recommended_next_action}
              </div>
              <div className="text-ink-muted">
                Provider: {latestBrief.provider} ({latestBrief.model_name}) • Confidence: {latestBrief.confidence}
              </div>
            </div>
          ) : (
            <p className="text-xs text-ink-muted">No AI research brief generated yet. Click &ldquo;Run AI Research&rdquo; above.</p>
          )}
        </Card>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5 mb-6">
        <Card title={`Detected Buying Signals (${data.signals.length})`}>
          <div className="space-y-2 max-h-64 overflow-y-auto text-xs">
            {data.signals.map((s: any) => (
              <div key={s.id} className="p-3 rounded-xl border border-subtle bg-elevated/60">
                <div className="flex justify-between font-semibold text-ink-primary mb-1">
                  <span>{s.category}</span>
                  <Badge variant={s.verification_status === "TRUE" ? "success" : "neutral"}>
                    {s.verification_status} ({s.confidence})
                  </Badge>
                </div>
                <p className="text-ink-secondary">{s.evidence_excerpt}</p>
              </div>
            ))}
          </div>
        </Card>

        <Card title={`Contacts & Buying Committee (${data.contacts.length})`}>
          <div className="space-y-2 max-h-64 overflow-y-auto text-xs">
            {data.contacts.map((ct: any) => (
              <div key={ct.id} className="p-3 rounded-xl border border-subtle flex justify-between items-center">
                <div>
                  <div className="font-semibold text-ink-primary">{ct.full_name}</div>
                  <div className="text-ink-muted">{ct.job_title} • {ct.department}</div>
                </div>
                <Badge variant="info">{ct.buying_committee_role}</Badge>
              </div>
            ))}
          </div>
        </Card>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <Card title="Technology Context & Evidence History">
          <div className="mb-3 flex flex-wrap gap-1.5">
            {techStack.length ? techStack.map((t: string) => <Badge key={t}>{t}</Badge>) : <span className="text-xs text-ink-muted">No tech stack detected</span>}
          </div>
          <div className="space-y-2 max-h-48 overflow-y-auto text-xs">
            {data.evidence.map((e: any) => (
              <div key={e.id} className="p-2.5 rounded-lg border border-subtle">
                <div className="font-medium text-ink-primary">{e.title || e.source_url}</div>
                <div className="text-ink-muted truncate">{e.source_url}</div>
              </div>
            ))}
          </div>
        </Card>

        <Card title="CRM Sync & Activity Timeline">
          <div className="space-y-2 max-h-60 overflow-y-auto text-xs">
            {data.crm_syncs.map((r: any) => (
              <div key={r.id} className="p-2.5 rounded-lg border border-subtle flex justify-between">
                <span className="text-ink-primary">HubSpot Sync ({r.dry_run ? "Dry Run" : "Live"})</span>
                <Badge variant={r.status === "synced" || r.status === "dry_run_ok" ? "success" : "danger"}>{r.status}</Badge>
              </div>
            ))}
            {data.sales_recommendations.map((rec: any) => (
              <div key={rec.id} className="p-3 rounded-lg border border-emerald-500/25 bg-emerald-500/5">
                <div className="font-medium text-ink-primary">{rec.recommended_action}</div>
                <pre className="mt-1.5 text-[11px] whitespace-pre-wrap text-ink-secondary">{rec.outreach_draft}</pre>
              </div>
            ))}
          </div>
        </Card>
      </div>
    </AppShell>
  );
}
