"use client";
import React, { useEffect, useState } from "react";
import { AppShell } from "@/components/layout/AppShell";
import { Button, Card, ErrorBanner, inputClass, PageHeader } from "@/components/ui/primitives";
import { apiFetch } from "@/lib/api";

export default function EvidencePage() {
  const [items, setItems] = useState<any[]>([]);
  const [companies, setCompanies] = useState<any[]>([]);
  const [companyId, setCompanyId] = useState("");
  const [sourceUrl, setSourceUrl] = useState("https://example.com/news");
  const [title, setTitle] = useState("");
  const [text, setText] = useState("");
  const [error, setError] = useState("");

  const load = () => {
    apiFetch("/api/evidence").then((r) => setItems(r.items || []));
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
      await apiFetch("/api/evidence", {
        method: "POST",
        body: JSON.stringify({ company_id: companyId, source_url: sourceUrl, title, text }),
      });
      setTitle("");
      setText("");
      load();
    } catch (err: any) {
      setError(err.message);
    }
  };

  return (
    <AppShell>
      <PageHeader
        title="Evidence Explorer"
        subtitle="Inspect collected public evidence documents or submit new public evidence for signal classification & scoring."
        breadcrumbs={[{ label: "GTM Intelligence" }, { label: "Evidence Explorer" }]}
      />
      {error && <div className="mb-4"><ErrorBanner message={error} /></div>}

      <Card title="Submit Public Evidence & Detect Signals" className="mb-6">
        <form onSubmit={handleAdd} className="space-y-3">
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5">
            <select value={companyId} onChange={(e) => setCompanyId(e.target.value)} className={inputClass}>
              {companies.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
            </select>
            <input required placeholder="Source URL" value={sourceUrl} onChange={(e) => setSourceUrl(e.target.value)} className={inputClass} />
            <input required placeholder="Document Title" value={title} onChange={(e) => setTitle(e.target.value)} className={inputClass} />
          </div>
          <textarea required placeholder="Paste public evidence excerpt (e.g. job posting, RFP, funding release)..." value={text} onChange={(e) => setText(e.target.value)} className={`${inputClass} h-20`} />
          <Button type="submit">Store Evidence & Run Signal Engine</Button>
        </form>
      </Card>

      <Card title={`Evidence Documents (${items.length})`}>
        <div className="space-y-2.5">
          {items.map((ev) => (
            <div key={ev.id} className="p-3.5 rounded-xl border border-subtle text-xs">
              <div className="font-semibold text-ink-primary">{ev.company_name} — {ev.title}</div>
              <div className="text-ink-muted mb-1">{ev.source_url} • Credibility: {ev.source_credibility}</div>
              <p className="text-ink-secondary">{ev.excerpt}</p>
            </div>
          ))}
        </div>
      </Card>
    </AppShell>
  );
}
