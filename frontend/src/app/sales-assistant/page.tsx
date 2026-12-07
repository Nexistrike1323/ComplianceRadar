"use client";
import React, { useEffect, useState } from "react";
import { AppShell } from "@/components/layout/AppShell";
import { Badge, Button, Card, inputClass, PageHeader } from "@/components/ui/primitives";
import { apiFetch } from "@/lib/api";

export default function SalesAssistantPage() {
  const [recs, setRecs] = useState<any[]>([]);
  const [companies, setCompanies] = useState<any[]>([]);
  const [companyId, setCompanyId] = useState("");

  const load = () => {
    apiFetch("/api/ai/recommendations").then((r) => setRecs(r.items || []));
    apiFetch("/api/companies").then((r) => {
      setCompanies(r.items || []);
      if (r.items?.length && !companyId) setCompanyId(r.items[0].id);
    });
  };

  useEffect(() => {
    load();
  }, []);

  const generateDraft = async () => {
    if (!companyId) return;
    await apiFetch(`/api/ai/sales-assistant/${companyId}`, { method: "POST" });
    load();
  };

  return (
    <AppShell>
      <PageHeader
        title="AI Sales Assistant"
        subtitle="Prepare personalized outreach drafts and meeting prep notes grounded in verified signals. Human approval required before sending."
        breadcrumbs={[{ label: "Revenue Operations" }, { label: "Sales Assistant" }]}
      />

      <Card title="Prepare Account Outreach & Meeting Notes" className="mb-6">
        <div className="flex flex-col sm:flex-row gap-2.5">
          <select value={companyId} onChange={(e) => setCompanyId(e.target.value)} className={`${inputClass} flex-1`}>
            {companies.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
          </select>
          <Button onClick={generateDraft}>Generate Outreach & Prep</Button>
        </div>
      </Card>

      <div className="space-y-4">
        {recs.map((r) => (
          <Card key={r.id} title={`${r.company_name} — ${r.recommended_action}`} action={<Badge variant="warning">{r.status}</Badge>}>
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-4 text-xs">
              <div>
                <div className="font-semibold text-ink-secondary mb-1.5">Outreach Draft</div>
                <pre className="p-3.5 bg-elevated border border-subtle rounded-xl text-ink-primary whitespace-pre-wrap">{r.outreach_draft}</pre>
              </div>
              <div>
                <div className="font-semibold text-ink-secondary mb-1.5">Meeting Preparation Notes</div>
                <pre className="p-3.5 bg-elevated border border-subtle rounded-xl text-ink-primary whitespace-pre-wrap">{r.meeting_prep}</pre>
              </div>
            </div>
          </Card>
        ))}
      </div>
    </AppShell>
  );
}
