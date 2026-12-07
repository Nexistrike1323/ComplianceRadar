"use client";
import React, { useEffect, useState } from "react";
import { AppShell } from "@/components/layout/AppShell";
import { Badge, Button, Card, ErrorBanner, inputClass, PageHeader } from "@/components/ui/primitives";
import { apiFetch } from "@/lib/api";

export default function RoutingPage() {
  const [rules, setRules] = useState<any[]>([]);
  const [approvals, setApprovals] = useState<any[]>([]);
  const [name, setName] = useState("");
  const [minScore, setMinScore] = useState(70);
  const [owner, setOwner] = useState("ae@company.com");
  const [error, setError] = useState("");

  const load = () => {
    apiFetch("/api/routing-rules").then((r) => setRules(r.items || []));
    apiFetch("/api/approvals").then((r) => setApprovals(r.items || []));
  };

  useEffect(() => {
    load();
  }, []);

  const createRule = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    try {
      await apiFetch("/api/routing-rules", {
        method: "POST",
        body: JSON.stringify({ name, min_gtm_score: Number(minScore), assign_owner_email: owner }),
      });
      setName("");
      load();
    } catch (err: any) {
      setError(err.message);
    }
  };

  const decide = async (id: string, decision: string) => {
    await apiFetch(`/api/approvals/${id}/decide`, {
      method: "POST",
      body: JSON.stringify({ decision }),
    });
    load();
  };

  return (
    <AppShell>
      <PageHeader
        title="Lead Routing & Human Approvals"
        subtitle="Configure score-based routing rules and approve CRM sync actions before execution."
        breadcrumbs={[{ label: "Revenue Operations" }, { label: "Lead Routing" }]}
      />
      {error && <div className="mb-4"><ErrorBanner message={error} /></div>}

      <Card title="Create Routing Rule" className="mb-6">
        <form onSubmit={createRule} className="grid grid-cols-1 sm:grid-cols-4 gap-2.5">
          <input required placeholder="Rule Name" value={name} onChange={(e) => setName(e.target.value)} className={inputClass} />
          <input type="number" placeholder="Min GTM Score" value={minScore} onChange={(e) => setMinScore(Number(e.target.value))} className={inputClass} />
          <input required placeholder="Owner Email" value={owner} onChange={(e) => setOwner(e.target.value)} className={inputClass} />
          <Button type="submit">Add Rule</Button>
        </form>
      </Card>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <Card title={`Routing Rules (${rules.length})`}>
          <div className="space-y-2.5 text-xs">
            {rules.map((r) => (
              <div key={r.id} className="p-3 rounded-xl border border-subtle flex justify-between items-center">
                <div>
                  <div className="font-semibold text-ink-primary">{r.name}</div>
                  <div className="text-ink-muted">Min Score: {r.min_gtm_score} • Owner: {r.assign_owner_email}</div>
                </div>
                <Badge variant="success">Active</Badge>
              </div>
            ))}
          </div>
        </Card>

        <Card title={`Human Approval Queue (${approvals.length})`}>
          <div className="space-y-2.5 text-xs">
            {approvals.map((a) => (
              <div key={a.id} className="p-3 rounded-xl border border-subtle">
                <div className="flex justify-between items-center mb-1">
                  <span className="font-semibold text-ink-primary">{a.company_name || a.action_type}</span>
                  <Badge variant={a.status === "approved" ? "success" : a.status === "rejected" ? "danger" : "warning"}>{a.status}</Badge>
                </div>
                {a.status === "pending" && (
                  <div className="flex gap-2 mt-2">
                    <Button size="sm" onClick={() => decide(a.id, "approved")}>Approve & Sync</Button>
                    <Button size="sm" variant="danger" onClick={() => decide(a.id, "rejected")}>Reject</Button>
                  </div>
                )}
              </div>
            ))}
          </div>
        </Card>
      </div>
    </AppShell>
  );
}
