"use client";
import React, { useState } from "react";
import { useRouter } from "next/navigation";
import { CheckCircle2, ShieldCheck } from "lucide-react";
import { apiFetch, setToken } from "@/lib/api";
import { ThemeToggle } from "@/components/theme/ThemeProvider";
import { Badge, Button, ErrorBanner, inputClass } from "@/components/ui/primitives";

const STEPS = [
  "1. Administrator Account",
  "2. Company Profile",
  "3. AI Provider (Ollama)",
  "4. HubSpot CRM (Optional)",
  "5. Slack Alerts (Optional)",
  "6. Data Sources",
  "7. Integration Tests",
  "8. Initial Accounts",
  "9. Run First Pipeline",
];

export default function SetupWizardPage() {
  const router = useRouter();
  const [step, setStep] = useState(0);
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");

  const [adminName, setAdminName] = useState("");
  const [adminEmail, setAdminEmail] = useState("");
  const [adminPassword, setAdminPassword] = useState("");

  const [companyName, setCompanyName] = useState("");
  const [companyDomain, setCompanyDomain] = useState("");
  const [icp, setIcp] = useState("B2B SaaS & Enterprise Security");

  const [ollamaUrl, setOllamaUrl] = useState("http://localhost:11434");
  const [ollamaModel, setOllamaModel] = useState("qwen2.5:3b");

  const [hubspotKey, setHubspotKey] = useState("");
  const [slackWebhook, setSlackWebhook] = useState("");

  const [testResults, setTestResults] = useState<any>(null);
  const [csvAccounts, setCsvAccounts] = useState(
    "name,domain,industry,geography\nAcme Cloud Security,acmecloud.example,Cybersecurity,United States"
  );

  const next = () => {
    setErr("");
    setMsg("");
    setStep((s) => Math.min(STEPS.length - 1, s + 1));
  };

  const handleCreateAdmin = async () => {
    setErr("");
    try {
      const res = await apiFetch("/api/auth/setup-admin", {
        method: "POST",
        body: JSON.stringify({ full_name: adminName, email: adminEmail, password: adminPassword }),
      });
      setToken(res.access_token);
      next();
    } catch (e: any) {
      setErr(e.message);
    }
  };

  const handleSaveProfile = async () => {
    setErr("");
    try {
      await apiFetch("/api/settings/company-profile", {
        method: "PUT",
        body: JSON.stringify({
          company_name: companyName || "My Organization",
          domain: companyDomain,
          target_icp: icp,
          setup_completed: true,
        }),
      });
      next();
    } catch (e: any) {
      setErr(e.message);
    }
  };

  const handleSaveAI = async () => {
    setErr("");
    try {
      await apiFetch("/api/integrations/ollama", {
        method: "PUT",
        body: JSON.stringify({
          is_enabled: true,
          config: { base_url: ollamaUrl, model: ollamaModel, active_provider: "ollama" },
        }),
      });
      next();
    } catch (e: any) {
      setErr(e.message);
    }
  };

  const handleSaveHubSpot = async () => {
    if (hubspotKey.trim()) {
      await apiFetch("/api/integrations/hubspot", {
        method: "PUT",
        body: JSON.stringify({ is_enabled: true, secret: hubspotKey.trim(), config: { dry_run: false } }),
      });
    }
    next();
  };

  const handleSaveSlack = async () => {
    if (slackWebhook.trim()) {
      await apiFetch("/api/integrations/slack", {
        method: "PUT",
        body: JSON.stringify({ is_enabled: true, secret: slackWebhook.trim() }),
      });
    }
    next();
  };

  const handleRunTests = async () => {
    setErr("");
    const [ollamaRes, hsRes, healthRes] = await Promise.all([
      apiFetch("/api/ai/test-ollama", { method: "POST" }).catch((e) => ({ ok: false, error: e.message })),
      apiFetch("/api/integrations/hubspot/test", { method: "POST" }).catch((e) => ({ ok: false, error: e.message })),
      apiFetch("/api/diagnostics/health").catch((e) => ({ status: "error", error: e.message })),
    ]);
    setTestResults({ ollama: ollamaRes, hubspot: hsRes, health: healthRes });
  };

  const handleImportOrDemo = async (useDemo: boolean) => {
    setErr("");
    try {
      if (useDemo) {
        await apiFetch("/api/settings/demo/seed", { method: "POST" });
        setMsg("Clearly labeled Demo Mode accounts loaded.");
      } else {
        const res = await apiFetch("/api/companies/import-csv", {
          method: "POST",
          body: JSON.stringify({ csv_text: csvAccounts }),
        });
        setMsg(`Imported ${res.created} account(s).`);
      }
      next();
    } catch (e: any) {
      setErr(e.message);
    }
  };

  const handleRunFirstPipeline = async () => {
    setErr("");
    try {
      await apiFetch("/api/automation/run", {
        method: "POST",
        body: JSON.stringify({ skip_web_fetch: true }),
      });
      router.push("/dashboard");
    } catch (e: any) {
      setErr(e.message);
    }
  };

  return (
    <div className="min-h-screen bg-app py-10 px-4 relative">
      <div className="absolute top-4 right-4">
        <ThemeToggle />
      </div>

      <div className="max-w-3xl mx-auto bg-surface border border-subtle rounded-2xl shadow-lg p-8">
        <div className="flex items-center justify-between mb-6">
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-xl bg-accent flex items-center justify-center text-white">
              <ShieldCheck className="w-5 h-5" />
            </div>
            <div>
              <h1 className="text-xl font-bold text-ink-primary">ComplianceRadar Setup Wizard</h1>
              <p className="text-xs text-ink-secondary mt-0.5">{STEPS[step]}</p>
            </div>
          </div>
          <Badge variant="info">Step {step + 1} / {STEPS.length}</Badge>
        </div>

        <div className="flex gap-1.5 mb-6">
          {STEPS.map((_, idx) => (
            <div
              key={idx}
              className={`h-1.5 flex-1 rounded-full transition-colors ${
                idx <= step ? "bg-accent" : "bg-elevated"
              }`}
            />
          ))}
        </div>

        {err && <div className="mb-4"><ErrorBanner message={err} /></div>}
        {msg && (
          <div className="mb-4 p-3 rounded-xl bg-emerald-500/10 border border-emerald-500/25 text-xs text-emerald-600 dark:text-emerald-400 flex items-center gap-2">
            <CheckCircle2 className="w-4 h-4" /> {msg}
          </div>
        )}

        {step === 0 && (
          <div className="space-y-4">
            <div className="flex items-center gap-2">
              <Badge variant="danger">Required</Badge>
              <span className="text-xs text-ink-secondary">Create your primary Administrator account</span>
            </div>
            <input className={inputClass} placeholder="Full Name" value={adminName} onChange={(e) => setAdminName(e.target.value)} />
            <input className={inputClass} placeholder="Admin Email" type="email" value={adminEmail} onChange={(e) => setAdminEmail(e.target.value)} />
            <input className={inputClass} placeholder="Password (min 8 characters)" type="password" value={adminPassword} onChange={(e) => setAdminPassword(e.target.value)} />
            <Button onClick={handleCreateAdmin}>Create Administrator & Continue</Button>
          </div>
        )}

        {step === 1 && (
          <div className="space-y-4">
            <div className="flex items-center gap-2">
              <Badge variant="danger">Required</Badge>
              <span className="text-xs text-ink-secondary">Configure your organization profile & ICP</span>
            </div>
            <input className={inputClass} placeholder="Your Company Name" value={companyName} onChange={(e) => setCompanyName(e.target.value)} />
            <input className={inputClass} placeholder="Your Domain (e.g. yourcompany.com)" value={companyDomain} onChange={(e) => setCompanyDomain(e.target.value)} />
            <input className={inputClass} placeholder="Target ICP" value={icp} onChange={(e) => setIcp(e.target.value)} />
            <Button onClick={handleSaveProfile}>Save Profile & Continue</Button>
          </div>
        )}

        {step === 2 && (
          <div className="space-y-4">
            <div className="flex items-center gap-2">
              <Badge variant="info">Default Local</Badge>
              <span className="text-xs text-ink-secondary">Local Ollama AI Configuration (no paid API required)</span>
            </div>
            <input className={inputClass} value={ollamaUrl} onChange={(e) => setOllamaUrl(e.target.value)} />
            <input className={inputClass} value={ollamaModel} onChange={(e) => setOllamaModel(e.target.value)} />
            <Button onClick={handleSaveAI}>Save AI Config & Continue</Button>
          </div>
        )}

        {step === 3 && (
          <div className="space-y-4">
            <div className="flex items-center gap-2">
              <Badge variant="warning">Optional</Badge>
              <span className="text-xs text-ink-secondary">Connect HubSpot CRM (or skip and configure later)</span>
            </div>
            <input className={inputClass} type="password" placeholder="HubSpot Private App Token (pat-...)" value={hubspotKey} onChange={(e) => setHubspotKey(e.target.value)} />
            <div className="flex gap-3">
              <Button onClick={handleSaveHubSpot}>Save & Continue</Button>
              <Button variant="secondary" onClick={next}>Skip for now</Button>
            </div>
          </div>
        )}

        {step === 4 && (
          <div className="space-y-4">
            <div className="flex items-center gap-2">
              <Badge variant="warning">Optional</Badge>
              <span className="text-xs text-ink-secondary">Connect Slack Incoming Webhook</span>
            </div>
            <input className={inputClass} type="password" placeholder="https://hooks.slack.com/services/..." value={slackWebhook} onChange={(e) => setSlackWebhook(e.target.value)} />
            <div className="flex gap-3">
              <Button onClick={handleSaveSlack}>Save & Continue</Button>
              <Button variant="secondary" onClick={next}>Skip for now</Button>
            </div>
          </div>
        )}

        {step === 5 && (
          <div className="space-y-4">
            <p className="text-sm text-ink-secondary">
              Public data source adapters (Company Websites, Careers Pages, SEC EDGAR, Public News/RFPs) are enabled with SSRF protection and rate limiting.
            </p>
            <Button onClick={next}>Confirm Data Sources & Continue</Button>
          </div>
        )}

        {step === 6 && (
          <div className="space-y-4">
            <Button variant="secondary" onClick={handleRunTests}>Run Integration Health Checks</Button>
            {testResults && (
              <pre className="p-3 bg-elevated border border-subtle rounded-xl text-xs text-ink-primary overflow-auto max-h-72">
                {JSON.stringify(testResults, null, 2)}
              </pre>
            )}
            <Button onClick={next}>Continue</Button>
          </div>
        )}

        {step === 7 && (
          <div className="space-y-4">
            <p className="text-xs text-ink-secondary">
              Import initial target accounts via CSV or load clearly labeled Demo Mode accounts to explore the platform:
            </p>
            <textarea className={`${inputClass} h-28 font-mono`} value={csvAccounts} onChange={(e) => setCsvAccounts(e.target.value)} />
            <div className="flex flex-wrap gap-3">
              <Button onClick={() => handleImportOrDemo(false)}>Import CSV Accounts</Button>
              <Button variant="secondary" onClick={() => handleImportOrDemo(true)}>Load Demo Mode Accounts</Button>
            </div>
          </div>
        )}

        {step === 8 && (
          <div className="space-y-4">
            <p className="text-sm text-ink-secondary">
              Setup is ready. Run your first 12-stage GTM Intelligence pipeline and open the Executive Dashboard.
            </p>
            <Button onClick={handleRunFirstPipeline}>Run First GTM Pipeline & Open Dashboard</Button>
          </div>
        )}
      </div>
    </div>
  );
}
