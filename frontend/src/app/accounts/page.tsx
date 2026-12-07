"use client";
import React, { useEffect, useState } from "react";
import Link from "next/link";
import { AppShell } from "@/components/layout/AppShell";
import { Badge, Button, Card, ErrorBanner, inputClass, LoadingState, PageHeader, tierVariant } from "@/components/ui/primitives";
import { apiFetch } from "@/lib/api";

export default function AccountsPage() {
  const [items, setItems] = useState<any[]>([]);
  const [q, setQ] = useState("");
  const [tierFilter, setTierFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [name, setName] = useState("");
  const [domain, setDomain] = useState("");
  const [industry, setIndustry] = useState("Cybersecurity");
  const [csvText, setCsvText] = useState("name,domain,industry,geography\n");
  const [compareIds, setCompareIds] = useState<string[]>([]);
  const [compareResult, setCompareResult] = useState<any>(null);

  const load = (query = q, tier = tierFilter) => {
    setLoading(true);
    const params = new URLSearchParams();
    if (query) params.set("q", query);
    if (tier) params.set("tier", tier);
    const qs = params.toString() ? `?${params.toString()}` : "";
    apiFetch(`/api/companies${qs}`)
      .then((res) => setItems(res.items || []))
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load("", "");
  }, []);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    try {
      await apiFetch("/api/companies", {
        method: "POST",
        body: JSON.stringify({ name, domain, industry }),
      });
      setName("");
      setDomain("");
      load();
    } catch (err: any) {
      setError(err.message);
    }
  };

  const handleCsv = async () => {
    setError("");
    try {
      await apiFetch("/api/companies/import-csv", {
        method: "POST",
        body: JSON.stringify({ csv_text: csvText }),
      });
      load();
    } catch (err: any) {
      setError(err.message);
    }
  };

  const toggleCompare = (id: string) => {
    setCompareIds((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id].slice(0, 4)));
  };

  const runCompare = async () => {
    if (compareIds.length < 2) return;
    const res = await apiFetch(`/api/companies/compare?ids=${compareIds.join(",")}`);
    setCompareResult(res.items);
  };

  return (
    <AppShell>
      <PageHeader
        title="Account Explorer"
        subtitle="Discover, import, normalize, deduplicate, and compare target accounts."
        breadcrumbs={[{ label: "GTM Intelligence" }, { label: "Account Explorer" }]}
        actions={
          <>
            <input
              value={q}
              onChange={(e) => setQ(e.target.value)}
              placeholder="Search name or domain..."
              className="px-3 py-1.5 border border-subtle rounded-lg text-xs bg-surface text-ink-primary"
            />
            <select
              value={tierFilter}
              onChange={(e) => { setTierFilter(e.target.value); load(q, e.target.value); }}
              className="px-3 py-1.5 border border-subtle rounded-lg text-xs bg-surface text-ink-primary"
            >
              <option value="">All Tiers</option>
              <option value="Hot">Hot</option>
              <option value="Warm">Warm</option>
              <option value="Cold">Cold</option>
              <option value="Insufficient Data">Insufficient Data</option>
            </select>
            <Button variant="secondary" size="sm" onClick={() => load(q, tierFilter)}>Search</Button>
            {compareIds.length >= 2 && (
              <Button size="sm" onClick={runCompare}>Compare ({compareIds.length})</Button>
            )}
          </>
        }
      />

      {error && <div className="mb-4"><ErrorBanner message={error} /></div>}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5 mb-6">
        <Card title="Add Target Company">
          <form onSubmit={handleCreate} className="grid grid-cols-1 sm:grid-cols-3 gap-2.5">
            <input required placeholder="Company Name" value={name} onChange={(e) => setName(e.target.value)} className={inputClass} />
            <input required placeholder="Domain (example.com)" value={domain} onChange={(e) => setDomain(e.target.value)} className={inputClass} />
            <input placeholder="Industry" value={industry} onChange={(e) => setIndustry(e.target.value)} className={inputClass} />
            <Button type="submit" className="sm:col-span-3">Create & Score Account</Button>
          </form>
        </Card>

        <Card title="Bulk CSV Import">
          <textarea value={csvText} onChange={(e) => setCsvText(e.target.value)} className={`${inputClass} h-16 font-mono mb-2.5`} />
          <Button variant="secondary" size="sm" onClick={handleCsv}>Import CSV</Button>
        </Card>
      </div>

      {compareResult && (
        <Card title="Account Comparison" className="mb-6" action={<Button variant="ghost" size="sm" onClick={() => setCompareResult(null)}>Close</Button>}>
          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left">
              <thead>
                <tr className="border-b border-subtle text-ink-muted">
                  <th className="py-2">Company</th>
                  <th>Domain</th>
                  <th>Industry</th>
                  <th>GTM Score</th>
                  <th>Tier</th>
                  <th>Verified Signals</th>
                  <th>Contacts</th>
                </tr>
              </thead>
              <tbody>
                {compareResult.map((c: any) => (
                  <tr key={c.company.id} className="border-b border-subtle">
                    <td className="py-2.5 font-medium text-ink-primary">{c.company.name}</td>
                    <td className="text-ink-secondary">{c.company.normalized_domain}</td>
                    <td className="text-ink-secondary">{c.company.industry}</td>
                    <td className="font-bold text-ink-primary">{c.score?.gtm_intent_score ?? 0}</td>
                    <td><Badge variant={tierVariant(c.score?.priority_tier)}>{c.score?.priority_tier || "Insufficient Data"}</Badge></td>
                    <td>{c.true_signals.length}</td>
                    <td>{c.contact_count}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}

      <Card title={`Target Accounts (${items.length})`}>
        {loading ? <LoadingState /> : (
          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left">
              <thead>
                <tr className="border-b border-subtle text-ink-muted">
                  <th className="py-2">Compare</th>
                  <th>Account</th>
                  <th>Domain</th>
                  <th>Industry</th>
                  <th>Enrichment</th>
                  <th>GTM Score</th>
                  <th>Priority</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {items.map((a) => (
                  <tr key={a.id} className="border-b border-subtle hover:bg-elevated/60 transition-colors">
                    <td className="py-2.5">
                      <input type="checkbox" checked={compareIds.includes(a.id)} onChange={() => toggleCompare(a.id)} />
                    </td>
                    <td className="font-medium text-ink-primary">
                      <Link href={`/accounts/${a.id}`} className="text-accent hover:underline">{a.name}</Link>{" "}
                      {a.is_demo ? <Badge variant="demo">DEMO</Badge> : null}
                    </td>
                    <td className="text-ink-secondary">{a.normalized_domain}</td>
                    <td className="text-ink-secondary">{a.industry}</td>
                    <td><Badge variant={a.enrichment_status === "enriched" ? "success" : "neutral"}>{a.enrichment_status}</Badge></td>
                    <td className="font-bold text-ink-primary">{a.gtm_intent_score}</td>
                    <td><Badge variant={tierVariant(a.priority_tier)}>{a.priority_tier}</Badge></td>
                    <td>
                      <Link href={`/accounts/${a.id}`} className="text-accent hover:underline font-medium">Account 360 →</Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </AppShell>
  );
}
