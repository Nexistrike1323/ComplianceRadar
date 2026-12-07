"use client";
import React, { useEffect, useState } from "react";
import { AppShell } from "@/components/layout/AppShell";
import { Badge, Button, Card, ErrorBanner, inputClass, PageHeader } from "@/components/ui/primitives";
import { apiFetch } from "@/lib/api";

export default function ContactsPage() {
  const [items, setItems] = useState<any[]>([]);
  const [companies, setCompanies] = useState<any[]>([]);
  const [companyId, setCompanyId] = useState("");
  const [fullName, setFullName] = useState("");
  const [jobTitle, setJobTitle] = useState("");
  const [role, setRole] = useState("Security Decision Maker");
  const [error, setError] = useState("");

  const load = () => {
    apiFetch("/api/contacts").then((r) => setItems(r.items || [])).catch((e) => setError(e.message));
    apiFetch("/api/companies").then((r) => {
      setCompanies(r.items || []);
      if (r.items?.length && !companyId) setCompanyId(r.items[0].id);
    });
  };

  useEffect(() => {
    load();
  }, []);

  const handleAdd = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    try {
      await apiFetch("/api/contacts", {
        method: "POST",
        body: JSON.stringify({ company_id: companyId, full_name: fullName, job_title: jobTitle, buying_committee_role: role }),
      });
      setFullName("");
      setJobTitle("");
      load();
    } catch (err: any) {
      setError(err.message);
    }
  };

  const markVerified = async (id: string) => {
    await apiFetch(`/api/contacts/${id}`, {
      method: "PATCH",
      body: JSON.stringify({ verification_status: "verified" }),
    });
    load();
  };

  return (
    <AppShell>
      <PageHeader
        title="Contacts & Buying Committee Intelligence"
        subtitle="Track verified contacts, public professional info, and buying committee roles without fabricating emails."
        breadcrumbs={[{ label: "GTM Intelligence" }, { label: "Contact Intelligence" }]}
      />
      {error && <div className="mb-4"><ErrorBanner message={error} /></div>}

      <Card title="Add Contact" className="mb-6">
        <form onSubmit={handleAdd} className="grid grid-cols-1 sm:grid-cols-4 gap-2.5">
          <select value={companyId} onChange={(e) => setCompanyId(e.target.value)} className={inputClass}>
            {companies.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
          </select>
          <input required placeholder="Full Name" value={fullName} onChange={(e) => setFullName(e.target.value)} className={inputClass} />
          <input required placeholder="Job Title" value={jobTitle} onChange={(e) => setJobTitle(e.target.value)} className={inputClass} />
          <select value={role} onChange={(e) => setRole(e.target.value)} className={inputClass}>
            {["Economic Buyer", "Technical Buyer", "Champion", "Influencer", "Security Decision Maker", "Procurement", "Executive Sponsor", "Unknown"].map((r) => (
              <option key={r} value={r}>{r}</option>
            ))}
          </select>
          <Button type="submit" className="sm:col-span-4">Save Contact</Button>
        </form>
      </Card>

      <Card title={`Contacts (${items.length})`}>
        <div className="overflow-x-auto">
          <table className="w-full text-xs text-left">
            <thead>
              <tr className="border-b border-subtle text-ink-muted"><th className="py-2">Name</th><th>Company</th><th>Title</th><th>Committee Role</th><th>Verification</th><th>Action</th></tr>
            </thead>
            <tbody>
              {items.map((ct) => (
                <tr key={ct.id} className="border-b border-subtle">
                  <td className="py-2.5 font-medium text-ink-primary">{ct.full_name}</td>
                  <td className="text-ink-secondary">{ct.company_name}</td>
                  <td className="text-ink-secondary">{ct.job_title}</td>
                  <td><Badge variant="info">{ct.buying_committee_role}</Badge></td>
                  <td><Badge variant={ct.verification_status === "verified" ? "success" : "neutral"}>{ct.verification_status}</Badge></td>
                  <td>
                    {ct.verification_status !== "verified" && (
                      <Button variant="secondary" size="sm" onClick={() => markVerified(ct.id)}>Mark Verified</Button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </AppShell>
  );
}
