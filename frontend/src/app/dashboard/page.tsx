"use client";
import React, { useEffect, useState } from "react";
import Link from "next/link";
import {
  Activity,
  Building2,
  CheckCircle2,
  Cpu,
  Download,
  Flame,
  Plug,
  Radio,
  RefreshCw,
  ShieldAlert,
  TrendingUp,
  Users,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { AppShell } from "@/components/layout/AppShell";
import {
  Badge,
  Button,
  Card,
  EmptyState,
  ErrorBanner,
  LoadingState,
  PageHeader,
  StatCard,
  tierVariant,
} from "@/components/ui/primitives";
import { apiFetch } from "@/lib/api";

const CHART_COLORS = [
  "var(--chart-1)",
  "var(--chart-2)",
  "var(--chart-3)",
  "var(--chart-4)",
  "var(--chart-5)",
  "var(--chart-6)",
];

const tooltipStyle = {
  backgroundColor: "var(--tooltip-bg)",
  borderColor: "var(--tooltip-border)",
  borderRadius: "0.75rem",
  fontSize: "12px",
  color: "var(--text-primary)",
};

export default function DashboardPage() {
  const [data, setData] = useState<any>(null);
  const [error, setError] = useState("");
  const [tierFilter, setTierFilter] = useState<string>("ALL");
  const [dateRange, setDateRange] = useState<string>("30d");

  const load = () => {
    apiFetch("/api/dashboard/overview")
      .then(setData)
      .catch((e) => setError(e.message));
  };

  useEffect(() => {
    load();
  }, []);

  const exportDashboardSnapshot = () => {
    if (!data) return;
    const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "complianceradar_dashboard_snapshot.json";
    a.click();
  };

  if (error) return <AppShell><ErrorBanner message={error} /></AppShell>;
  if (!data) return <AppShell><LoadingState label="Loading Executive GTM Dashboard..." /></AppShell>;

  const k = data.kpis;
  const c = data.charts;
  const f = data.feeds;

  const topAccountsFiltered = (c.top_10_accounts || []).filter(
    (a: any) => tierFilter === "ALL" || a.priority_tier === tierFilter
  );

  const sliceByDate = (arr: any[]) => {
    if (!arr) return [];
    if (dateRange === "7d") return arr.slice(-7);
    if (dateRange === "30d") return arr.slice(-30);
    return arr;
  };

  return (
    <AppShell>
      <PageHeader
        title="Executive GTM Dashboard"
        subtitle="Real-time B2B buying-intent intelligence, account prioritization, and pipeline automation metrics."
        breadcrumbs={[{ label: "Command Center" }, { label: "Executive Dashboard" }]}
        actions={
          <>
            <select
              value={dateRange}
              onChange={(e) => setDateRange(e.target.value)}
              className="px-3 py-1.5 border border-subtle rounded-lg text-xs bg-surface text-ink-primary"
            >
              <option value="7d">Last 7 Days</option>
              <option value="30d">Last 30 Days</option>
              <option value="all">All Time</option>
            </select>
            <select
              value={tierFilter}
              onChange={(e) => setTierFilter(e.target.value)}
              className="px-3 py-1.5 border border-subtle rounded-lg text-xs bg-surface text-ink-primary"
            >
              <option value="ALL">All Priority Tiers</option>
              <option value="Hot">Hot</option>
              <option value="Warm">Warm</option>
              <option value="Cold">Cold</option>
            </select>
            <Button variant="secondary" size="sm" onClick={exportDashboardSnapshot}>
              <Download className="w-3.5 h-3.5" /> Export
            </Button>
            <Button size="sm" onClick={load}>
              <RefreshCw className="w-3.5 h-3.5" /> Refresh
            </Button>
          </>
        }
      />

      {/* 14 Live DB-Computed KPI Cards */}
      <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-7 gap-3 mb-6">
        <StatCard label="Total Accounts" value={k.total_target_accounts} icon={<Building2 className="w-3.5 h-3.5" />} />
        <StatCard label="Discovered" value={k.discovered_companies} />
        <StatCard label="Enriched" value={k.enriched_companies} icon={<CheckCircle2 className="w-3.5 h-3.5" />} />
        <StatCard label="With Signals" value={k.companies_with_active_signals} icon={<Radio className="w-3.5 h-3.5" />} />
        <StatCard label="Hot Accounts" value={k.hot_accounts} icon={<Flame className="w-3.5 h-3.5 text-rose-500" />} />
        <StatCard label="Warm Accounts" value={k.warm_accounts} />
        <StatCard label="Cold Accounts" value={k.cold_accounts} />
        <StatCard label="Avg GTM Score" value={k.avg_gtm_intent_score} icon={<TrendingUp className="w-3.5 h-3.5" />} />
        <StatCard label="New Signals" value={k.new_signals_detected} />
        <StatCard label="Research Cov." value={`${k.research_coverage_pct}%`} icon={<Cpu className="w-3.5 h-3.5" />} />
        <StatCard label="Contacts" value={k.contacts_identified} icon={<Users className="w-3.5 h-3.5" />} />
        <StatCard label="HubSpot Sync" value={k.hubspot_sync_status} icon={<Plug className="w-3.5 h-3.5" />} />
        <StatCard label="Slack Status" value={k.slack_notification_status} />
        <StatCard label="Pipeline Rate" value={`${k.pipeline_success_rate}%`} icon={<Activity className="w-3.5 h-3.5" />} />
      </div>

      {/* 10 Interactive Charts */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5 mb-6">
        <Card title="1. GTM Intent Score Trends" subtitle="Average deterministic intent score over time">
          {c.score_trends.length === 0 ? (
            <EmptyState title="No score history yet" description="Run scoring or the GTM pipeline to record trends." />
          ) : (
            <div className="h-60">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={sliceByDate(c.score_trends)}>
                  <CartesianGrid strokeDasharray="3 3" stroke="var(--chart-grid)" />
                  <XAxis dataKey="date" tick={{ fontSize: 11, fill: "var(--chart-axis)" }} />
                  <YAxis domain={[0, 100]} tick={{ fontSize: 11, fill: "var(--chart-axis)" }} />
                  <Tooltip contentStyle={tooltipStyle} />
                  <Legend wrapperStyle={{ fontSize: "11px" }} />
                  <Line name="Avg Intent Score" type="monotone" dataKey="avg_score" stroke="var(--chart-1)" strokeWidth={2.5} dot={{ r: 3 }} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          )}
        </Card>

        <Card title="2. Buying Signal Distribution" subtitle="Verified TRUE signals across 6 categories">
          {c.signal_distribution.length === 0 ? (
            <EmptyState title="No verified signals" description="Collect evidence to detect buying signals." />
          ) : (
            <div className="h-60">
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie data={c.signal_distribution} dataKey="count" nameKey="category" innerRadius={50} outerRadius={85} paddingAngle={2}>
                    {c.signal_distribution.map((_: any, i: number) => (
                      <Cell key={i} fill={CHART_COLORS[i % CHART_COLORS.length]} />
                    ))}
                  </Pie>
                  <Tooltip contentStyle={tooltipStyle} />
                  <Legend wrapperStyle={{ fontSize: "11px" }} />
                </PieChart>
              </ResponsiveContainer>
            </div>
          )}
        </Card>

        <Card title="3. Account Priority Distribution" subtitle="Accounts grouped by deterministic priority tier">
          <div className="h-60">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={c.priority_distribution}>
                <CartesianGrid strokeDasharray="3 3" stroke="var(--chart-grid)" />
                <XAxis dataKey="tier" tick={{ fontSize: 11, fill: "var(--chart-axis)" }} />
                <YAxis tick={{ fontSize: 11, fill: "var(--chart-axis)" }} />
                <Tooltip contentStyle={tooltipStyle} />
                <Bar name="Accounts" dataKey="count" fill="var(--chart-1)" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card title="4. Company Discovery Funnel" subtitle="Progression from discovery to Hot tier">
          <div className="h-60">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={c.discovery_funnel} layout="vertical">
                <CartesianGrid strokeDasharray="3 3" stroke="var(--chart-grid)" />
                <XAxis type="number" tick={{ fontSize: 11, fill: "var(--chart-axis)" }} />
                <YAxis dataKey="stage" type="category" width={95} tick={{ fontSize: 11, fill: "var(--chart-axis)" }} />
                <Tooltip contentStyle={tooltipStyle} />
                <Bar name="Accounts" dataKey="count" fill="var(--chart-2)" radius={[0, 6, 6, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card title="5. Top 10 Target Accounts" subtitle="Highest-scoring accounts ready for outreach">
          <div className="h-60">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={topAccountsFiltered} layout="vertical">
                <CartesianGrid strokeDasharray="3 3" stroke="var(--chart-grid)" />
                <XAxis type="number" domain={[0, 100]} tick={{ fontSize: 11, fill: "var(--chart-axis)" }} />
                <YAxis dataKey="name" type="category" width={125} tick={{ fontSize: 10, fill: "var(--chart-axis)" }} />
                <Tooltip contentStyle={tooltipStyle} />
                <Bar name="GTM Score" dataKey="score" fill="var(--chart-3)" radius={[0, 6, 6, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card title="6. GTM Signal Trends" subtitle="New verified signals observed over time">
          <div className="h-60">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={sliceByDate(c.signal_trends)}>
                <CartesianGrid strokeDasharray="3 3" stroke="var(--chart-grid)" />
                <XAxis dataKey="date" tick={{ fontSize: 11, fill: "var(--chart-axis)" }} />
                <YAxis tick={{ fontSize: 11, fill: "var(--chart-axis)" }} />
                <Tooltip contentStyle={tooltipStyle} />
                <Line name="Signals" type="monotone" dataKey="count" stroke="var(--chart-5)" strokeWidth={2.5} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card title="7. Account Enrichment Progress">
          <div className="h-52">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={c.enrichment_progress}>
                <CartesianGrid strokeDasharray="3 3" stroke="var(--chart-grid)" />
                <XAxis dataKey="status" tick={{ fontSize: 11, fill: "var(--chart-axis)" }} />
                <YAxis tick={{ fontSize: 11, fill: "var(--chart-axis)" }} />
                <Tooltip contentStyle={tooltipStyle} />
                <Bar name="Accounts" dataKey="count" fill="var(--chart-4)" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card title="8. Pipeline Execution History">
          {c.pipeline_history.length === 0 ? (
            <EmptyState title="No pipeline runs" description="Run the pipeline from Automation Center." />
          ) : (
            <div className="space-y-2 max-h-52 overflow-y-auto text-xs">
              {c.pipeline_history.map((r: any, i: number) => (
                <div key={i} className="flex items-center justify-between p-2.5 rounded-lg bg-elevated border border-subtle">
                  <span className="text-ink-primary font-medium">{r.time} <span className="text-ink-muted">({r.trigger_type})</span></span>
                  <Badge variant={r.status === "completed" ? "success" : "danger"}>{r.status}</Badge>
                </div>
              ))}
            </div>
          )}
        </Card>

        <Card title="9. CRM Synchronization Trends">
          <div className="h-52">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={c.crm_sync_trends}>
                <CartesianGrid strokeDasharray="3 3" stroke="var(--chart-grid)" />
                <XAxis dataKey="status" tick={{ fontSize: 11, fill: "var(--chart-axis)" }} />
                <YAxis tick={{ fontSize: 11, fill: "var(--chart-axis)" }} />
                <Tooltip contentStyle={tooltipStyle} />
                <Bar name="Syncs" dataKey="count" fill="var(--chart-3)" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card title="10. Sales Pipeline Activity">
          <div className="h-52">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={c.sales_pipeline_activity}>
                <CartesianGrid strokeDasharray="3 3" stroke="var(--chart-grid)" />
                <XAxis dataKey="status" tick={{ fontSize: 11, fill: "var(--chart-axis)" }} />
                <YAxis tick={{ fontSize: 11, fill: "var(--chart-axis)" }} />
                <Tooltip contentStyle={tooltipStyle} />
                <Bar name="Leads" dataKey="count" fill="var(--chart-5)" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>
      </div>

      {/* Operational Feeds */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <Card title="Top Accounts to Contact Today" action={<Link href="/accounts" className="text-xs text-accent hover:underline">View all →</Link>}>
          <div className="space-y-2">
            {(f.top_accounts || []).length === 0 ? (
              <EmptyState title="No scored accounts" description="Add accounts or run the pipeline." />
            ) : (
              (f.top_accounts || []).map((acc: any) => (
                <Link
                  key={acc.id}
                  href={`/accounts/${acc.id}`}
                  className="flex items-center justify-between p-3 rounded-xl border border-subtle hover:bg-elevated transition-colors"
                >
                  <div>
                    <div className="text-sm font-semibold text-ink-primary flex items-center gap-2">
                      {acc.name} {acc.is_demo ? <Badge variant="demo">DEMO</Badge> : null}
                    </div>
                    <div className="text-xs text-ink-muted">{acc.normalized_domain}</div>
                  </div>
                  <div className="flex items-center gap-2.5">
                    <span className="text-sm font-bold text-ink-primary">{acc.score}</span>
                    <Badge variant={tierVariant(acc.priority_tier)}>{acc.priority_tier}</Badge>
                  </div>
                </Link>
              ))
            )}
          </div>
        </Card>

        <Card title="Newly Detected Buying Signals" action={<Link href="/signals" className="text-xs text-accent hover:underline">Explore →</Link>}>
          <div className="space-y-2 max-h-72 overflow-y-auto">
            {(f.recent_signals || []).length === 0 ? (
              <EmptyState title="No signals detected" description="Submit public evidence to detect buying signals." />
            ) : (
              (f.recent_signals || []).map((s: any) => (
                <div key={s.id} className="p-3 rounded-xl border border-subtle bg-elevated/50 text-xs flex items-center justify-between">
                  <div>
                    <span className="font-semibold text-ink-primary">{s.company_name}</span>
                    <span className="text-ink-muted ml-2">{s.category}</span>
                  </div>
                  <Badge variant={s.verification_status === "TRUE" ? "success" : "neutral"}>{s.verification_status}</Badge>
                </div>
              ))
            )}
          </div>
        </Card>

        <Card title="Latest AI Research Summaries" action={<Link href="/ai-research" className="text-xs text-accent hover:underline">Open Center →</Link>}>
          <div className="space-y-2 max-h-60 overflow-y-auto text-xs">
            {(f.latest_research || []).length === 0 ? (
              <EmptyState title="No AI briefs yet" description="Run AI research on any target account." />
            ) : (
              (f.latest_research || []).map((b: any) => (
                <Link key={b.id} href={`/accounts/${b.company_id}`} className="block p-3 rounded-xl border border-subtle hover:bg-elevated">
                  <div className="font-semibold text-ink-primary mb-1">{b.company_name}</div>
                  <p className="text-ink-secondary line-clamp-2">{b.summary}</p>
                </Link>
              ))
            )}
          </div>
        </Card>

        <Card title="Failed Jobs & Alerts" action={<Link href="/debugger" className="text-xs text-accent hover:underline">Open Debugger →</Link>}>
          <div className="space-y-2 max-h-60 overflow-y-auto text-xs">
            {(f.failed_jobs || []).length === 0 && (f.slack_alerts || []).length === 0 ? (
              <EmptyState title="All systems nominal" description="No failed pipeline runs or alert errors." />
            ) : (
              <>
                {(f.failed_jobs || []).map((j: any) => (
                  <div key={j.id} className="p-2.5 rounded-xl border border-red-500/25 bg-red-500/10 flex items-center justify-between">
                    <span className="flex items-center gap-1.5 text-red-600 dark:text-red-400 font-medium">
                      <ShieldAlert className="w-3.5 h-3.5" /> Run {j.correlation_id} failed
                    </span>
                    <span className="text-ink-muted">{j.started_at}</span>
                  </div>
                ))}
                {(f.slack_alerts || []).map((a: any) => (
                  <div key={a.id} className="p-2.5 rounded-xl border border-subtle bg-elevated/50 flex items-center justify-between">
                    <span className="truncate max-w-xs text-ink-primary">{a.alert_type}: {a.message_preview}</span>
                    <Badge variant={a.status === "sent" ? "success" : "danger"}>{a.status}</Badge>
                  </div>
                ))}
              </>
            )}
          </div>
        </Card>
      </div>
    </AppShell>
  );
}
