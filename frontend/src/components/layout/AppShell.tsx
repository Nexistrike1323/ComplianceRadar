"use client";
import React, { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  Activity,
  Bot,
  Building2,
  Cpu,
  FileSearch,
  GitBranch,
  LayoutDashboard,
  LogOut,
  Menu,
  MessageSquare,
  Plug,
  Radio,
  ScrollText,
  Search,
  Settings,
  ShieldCheck,
  Sparkles,
  Terminal,
  Users,
  Workflow,
  X,
} from "lucide-react";
import { apiFetch, clearToken, getToken } from "@/lib/api";
import { ThemeToggle } from "@/components/theme/ThemeProvider";

const NAV_GROUPS = [
  {
    label: "Command Center",
    items: [
      { href: "/dashboard", label: "Executive Dashboard", icon: LayoutDashboard },
      { href: "/health", label: "System Health", icon: Activity },
    ],
  },
  {
    label: "GTM Intelligence",
    items: [
      { href: "/accounts", label: "Account Explorer", icon: Building2 },
      { href: "/contacts", label: "Contact Intelligence", icon: Users },
      { href: "/signals", label: "Buying Signals", icon: Radio },
      { href: "/evidence", label: "Evidence Explorer", icon: FileSearch },
      { href: "/ai-research", label: "AI Research Center", icon: Cpu },
    ],
  },
  {
    label: "Revenue Operations",
    items: [
      { href: "/pipeline", label: "Pipeline Generation", icon: Workflow },
      { href: "/routing", label: "Lead Routing", icon: GitBranch },
      { href: "/sales-assistant", label: "Sales Assistant", icon: Sparkles },
    ],
  },
  {
    label: "Integrations & Automation",
    items: [
      { href: "/integrations/hubspot", label: "HubSpot CRM", icon: Plug },
      { href: "/integrations/slack", label: "Slack Alerting", icon: MessageSquare },
      { href: "/automation", label: "Automation Center", icon: Bot },
    ],
  },
  {
    label: "Diagnostics & Governance",
    items: [
      { href: "/debugger", label: "System Debugger", icon: Terminal },
      { href: "/settings", label: "Settings Center", icon: Settings },
      { href: "/users", label: "User Management", icon: ShieldCheck },
      { href: "/audit-logs", label: "Audit Logs", icon: ScrollText },
    ],
  },
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const [user, setUser] = useState<{ full_name: string; email: string; role_name: string } | null>(null);
  const [healthStatus, setHealthStatus] = useState<string>("checking");
  const [mobileOpen, setMobileOpen] = useState(false);
  const [globalQuery, setGlobalQuery] = useState("");
  const [searchResults, setSearchResults] = useState<any[]>([]);

  useEffect(() => {
    if (!getToken()) {
      router.push("/login");
      return;
    }
    apiFetch("/api/auth/me").then(setUser).catch(() => router.push("/login"));
    apiFetch("/api/diagnostics/health")
      .then((h) => setHealthStatus(h.status || "healthy"))
      .catch(() => setHealthStatus("degraded"));
  }, [router]);

  useEffect(() => {
    if (!globalQuery.trim()) {
      setSearchResults([]);
      return;
    }
    const t = setTimeout(() => {
      apiFetch(`/api/companies?q=${encodeURIComponent(globalQuery.trim())}`)
        .then((r) => setSearchResults((r.items || []).slice(0, 6)))
        .catch(() => setSearchResults([]));
    }, 200);
    return () => clearTimeout(t);
  }, [globalQuery]);

  const handleLogout = () => {
    clearToken();
    router.push("/login");
  };

  const sidebarContent = (
    <>
      <div className="px-5 py-4 border-b border-slate-800/80 flex items-center justify-between">
        <Link href="/dashboard" className="flex items-center gap-2.5">
          <div className="w-8 h-8 rounded-lg bg-blue-600 flex items-center justify-center font-bold text-white text-sm shadow-sm">
            CR
          </div>
          <div>
            <div className="text-sm font-semibold text-white tracking-tight">ComplianceRadar</div>
            <div className="text-[11px] text-slate-400">Enterprise GTM Platform</div>
          </div>
        </Link>
        <button className="lg:hidden text-slate-400 hover:text-white" onClick={() => setMobileOpen(false)}>
          <X className="w-4 h-4" />
        </button>
      </div>

      <nav className="flex-1 overflow-y-auto py-4 px-3 space-y-5">
        {NAV_GROUPS.map((group) => (
          <div key={group.label}>
            <div className="px-3 mb-1.5 text-[10px] font-semibold uppercase tracking-wider text-slate-500">
              {group.label}
            </div>
            <div className="space-y-0.5">
              {group.items.map((item) => {
                const Icon = item.icon;
                const active =
                  pathname === item.href ||
                  (item.href !== "/dashboard" && pathname?.startsWith(item.href));
                return (
                  <Link
                    key={item.href}
                    href={item.href}
                    onClick={() => setMobileOpen(false)}
                    className={`flex items-center gap-2.5 px-3 py-2 rounded-lg text-xs font-medium transition-colors ${
                      active
                        ? "bg-blue-600 text-white shadow-sm"
                        : "text-slate-300 hover:bg-slate-800/70 hover:text-white"
                    }`}
                  >
                    <Icon className="w-4 h-4 shrink-0" />
                    <span>{item.label}</span>
                  </Link>
                );
              })}
            </div>
          </div>
        ))}
      </nav>

      <div className="p-4 border-t border-slate-800/80 text-xs">
        {user && (
          <div className="mb-3 flex items-center gap-2.5">
            <div className="w-7 h-7 rounded-full bg-slate-800 border border-slate-700 flex items-center justify-center text-[11px] font-semibold text-blue-400">
              {user.full_name?.charAt(0)?.toUpperCase() || "U"}
            </div>
            <div className="min-w-0">
              <div className="font-medium text-white truncate">{user.full_name}</div>
              <div className="text-[11px] text-slate-400 truncate">{user.role_name}</div>
            </div>
          </div>
        )}
        <button
          onClick={handleLogout}
          className="w-full flex items-center justify-center gap-1.5 px-3 py-1.5 rounded-lg bg-slate-800/80 hover:bg-slate-700 text-slate-200 text-xs transition-colors"
        >
          <LogOut className="w-3.5 h-3.5" /> Sign Out
        </button>
      </div>
    </>
  );

  return (
    <div className="min-h-screen flex bg-app text-ink-primary">
      {/* Desktop Sidebar */}
      <aside className="hidden lg:flex w-64 bg-sidebar text-slate-200 flex-col shrink-0 border-r border-slate-800/60">
        {sidebarContent}
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex">
          <div className="w-64 bg-sidebar text-slate-200 flex flex-col h-full">{sidebarContent}</div>
          <div className="flex-1 bg-black/50" onClick={() => setMobileOpen(false)} />
        </div>
      )}

      <div className="flex-1 min-w-0 flex flex-col">
        {/* Top Header Bar */}
        <header className="h-14 border-b border-subtle bg-surface/90 backdrop-blur px-4 sm:px-6 flex items-center justify-between gap-4 sticky top-0 z-30">
          <div className="flex items-center gap-3 flex-1 max-w-md relative">
            <button
              className="lg:hidden p-1.5 rounded-lg border border-subtle text-ink-secondary"
              onClick={() => setMobileOpen(true)}
            >
              <Menu className="w-4 h-4" />
            </button>
            <div className="relative flex-1">
              <Search className="w-3.5 h-3.5 text-ink-muted absolute left-3 top-1/2 -translate-y-1/2" />
              <input
                value={globalQuery}
                onChange={(e) => setGlobalQuery(e.target.value)}
                placeholder="Search target accounts or domains..."
                className="w-full pl-8 pr-3 py-1.5 rounded-lg text-xs bg-elevated border border-subtle text-ink-primary placeholder:text-ink-muted focus:outline-none focus:ring-2 focus:ring-accent/40"
              />
              {searchResults.length > 0 && (
                <div className="absolute left-0 right-0 mt-1.5 bg-surface border border-subtle rounded-xl shadow-lg overflow-hidden z-40">
                  {searchResults.map((acc) => (
                    <Link
                      key={acc.id}
                      href={`/accounts/${acc.id}`}
                      onClick={() => {
                        setGlobalQuery("");
                        setSearchResults([]);
                      }}
                      className="flex items-center justify-between px-3 py-2 text-xs hover:bg-elevated border-b border-subtle last:border-none"
                    >
                      <span className="font-medium text-ink-primary">{acc.name}</span>
                      <span className="text-ink-muted">{acc.normalized_domain}</span>
                    </Link>
                  ))}
                </div>
              )}
            </div>
          </div>

          <div className="flex items-center gap-2.5">
            <Link
              href="/health"
              className={`hidden sm:inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[11px] font-medium border ${
                healthStatus === "healthy"
                  ? "bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 border-emerald-500/25"
                  : "bg-amber-500/10 text-amber-600 dark:text-amber-400 border-amber-500/25"
              }`}
            >
              <span
                className={`w-1.5 h-1.5 rounded-full ${
                  healthStatus === "healthy" ? "bg-emerald-500" : "bg-amber-500"
                }`}
              />
              System: {healthStatus}
            </Link>
            <ThemeToggle />
          </div>
        </header>

        <main className="flex-1 min-w-0 overflow-y-auto">
          <div className="max-w-7xl mx-auto p-4 sm:p-6">{children}</div>
        </main>
      </div>
    </div>
  );
}
