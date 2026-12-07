"use client";
import React, { useEffect, useState } from "react";
import { AppShell } from "@/components/layout/AppShell";
import { Badge, Button, Card, PageHeader } from "@/components/ui/primitives";
import { apiFetch } from "@/lib/api";

export default function SignalsPage() {
  const [items, setItems] = useState<any[]>([]);
  const [cat, setCat] = useState("");

  const load = (category = cat) => {
    apiFetch(`/api/signals${category ? `?category=${category}` : ""}`).then((r) => setItems(r.items || []));
  };

  useEffect(() => {
    load("");
  }, []);

  const verify = async (id: string, status: string) => {
    await apiFetch(`/api/signals/${id}/verify`, {
      method: "PATCH",
      body: JSON.stringify({ verification_status: status }),
    });
    load();
  };

  return (
    <AppShell>
      <PageHeader
        title="GTM Buying Signals"
        subtitle="6-category evidence-backed buying signals with TRUE / FALSE / UNKNOWN verification."
        breadcrumbs={[{ label: "GTM Intelligence" }, { label: "Buying Signals" }]}
        actions={
          <select
            value={cat}
            onChange={(e) => { setCat(e.target.value); load(e.target.value); }}
            className="px-3 py-1.5 border border-subtle rounded-lg text-xs bg-surface text-ink-primary"
          >
            <option value="">All 6 Categories</option>
            <option value="security_hiring">Security Hiring</option>
            <option value="vendor_evaluation">Vendor Evaluation</option>
            <option value="funding_growth">Funding & Growth</option>
            <option value="compliance_initiative">Compliance Initiative</option>
            <option value="market_expansion">Market Expansion</option>
            <option value="security_incident">Security Incident</option>
          </select>
        }
      />

      <Card title={`Signal Observations (${items.length})`}>
        <div className="space-y-3">
          {items.map((s) => (
            <div key={s.id} className="p-4 rounded-xl border border-subtle bg-elevated/50 text-xs">
              <div className="flex flex-wrap items-center justify-between gap-2 mb-1.5">
                <div className="font-semibold text-ink-primary">
                  {s.company_name} — <span className="text-accent">{s.category}</span>
                </div>
                <div className="flex items-center gap-1.5">
                  <Badge variant={s.verification_status === "TRUE" ? "success" : s.verification_status === "FALSE" ? "danger" : "neutral"}>
                    {s.verification_status} ({s.confidence})
                  </Badge>
                  <Button size="sm" onClick={() => verify(s.id, "TRUE")}>TRUE</Button>
                  <Button size="sm" variant="danger" onClick={() => verify(s.id, "FALSE")}>FALSE</Button>
                </div>
              </div>
              <p className="text-ink-primary mb-1.5">{s.evidence_excerpt}</p>
              <div className="text-ink-muted">{s.classification_rationale} • Source: {s.source_url}</div>
            </div>
          ))}
        </div>
      </Card>
    </AppShell>
  );
}
