"use client";
import React, { useEffect, useState } from "react";
import { AppShell } from "@/components/layout/AppShell";
import { Badge, Button, Card, ErrorBanner, inputClass, PageHeader } from "@/components/ui/primitives";
import { apiFetch } from "@/lib/api";

export default function PipelineGenerationPage() {
  const [leads, setLeads] = useState<any[]>([]);
  const [email, setEmail] = useState("");
  const [fullName, setFullName] = useState("");
  const [companyName, setCompanyName] = useState("");
  const [error, setError] = useState("");

  const load = () => {
    apiFetch("/api/leads").then((r) => setLeads(r.items || [])).catch((e) => setError(e.message));
  };

  useEffect(() => {
    load();
  }, []);

  const submitLead = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    try {
      await apiFetch("/api/leads/webhook", {
        method: "POST",
        body: JSON.stringify({ email, full_name: fullName, company_name: companyName, source: "dashboard_capture" }),
      });
      setEmail("");
      setFullName("");
      setCompanyName("");
      load();
    } catch (err: any) {
      setError(err.message);
    }
  };

  return (
    <AppShell>
      <PageHeader
        title="Pipeline Generation & Inbound Leads"
        subtitle="Capture inbound leads via API/webhook, match to target accounts, score, and route automatically."
        breadcrumbs={[{ label: "Revenue Operations" }, { label: "Pipeline Generation" }]}
      />
      {error && <div className="mb-4"><ErrorBanner message={error} /></div>}

      <Card title="Capture Inbound Lead (POST /api/leads/webhook)" className="mb-6">
        <form onSubmit={submitLead} className="grid grid-cols-1 sm:grid-cols-4 gap-2.5">
          <input required type="email" placeholder="Lead Email" value={email} onChange={(e) => setEmail(e.target.value)} className={inputClass} />
          <input placeholder="Full Name" value={fullName} onChange={(e) => setFullName(e.target.value)} className={inputClass} />
          <input placeholder="Company Name" value={companyName} onChange={(e) => setCompanyName(e.target.value)} className={inputClass} />
          <Button type="submit">Capture & Route Lead</Button>
        </form>
      </Card>

      <Card title={`Lead Records (${leads.length})`}>
        <div className="overflow-x-auto">
          <table className="w-full text-xs text-left">
            <thead>
              <tr className="border-b border-subtle text-ink-muted"><th className="py-2">Email</th><th>Name</th><th>Domain</th><th>Status</th><th>Owner</th><th>Score</th></tr>
            </thead>
            <tbody>
              {leads.map((l) => (
                <tr key={l.id} className="border-b border-subtle">
                  <td className="py-2.5 font-medium text-ink-primary">{l.email}</td>
                  <td className="text-ink-secondary">{l.full_name}</td>
                  <td className="text-ink-secondary">{l.domain}</td>
                  <td><Badge variant={l.qualification_status === "qualified" ? "success" : "neutral"}>{l.qualification_status}</Badge></td>
                  <td className="text-ink-secondary">{l.assigned_owner || "Unassigned"}</td>
                  <td className="font-bold text-ink-primary">{l.lead_score}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </AppShell>
  );
}
