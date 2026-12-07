import fs from "node:fs";
import path from "node:path";
import assert from "node:assert/strict";

const FRONTEND_DIR = path.resolve(process.cwd(), "frontend");

// 1. Validate package.json & tsconfig.json
const pkg = JSON.parse(fs.readFileSync(path.join(FRONTEND_DIR, "package.json"), "utf-8"));
assert.equal(pkg.name, "complianceradar-frontend");
assert.ok(pkg.dependencies.next);
assert.ok(pkg.dependencies.recharts);
assert.ok(pkg.dependencies["lucide-react"]);

const tsc = JSON.parse(fs.readFileSync(path.join(FRONTEND_DIR, "tsconfig.json"), "utf-8"));
assert.equal(tsc.compilerOptions.strict, true);

// 2. Verify all 20 required navigable Next.js pages exist
const REQUIRED_PAGES = [
  "src/app/login/page.tsx",
  "src/app/setup/page.tsx",
  "src/app/dashboard/page.tsx",
  "src/app/accounts/page.tsx",
  "src/app/accounts/[id]/page.tsx",
  "src/app/contacts/page.tsx",
  "src/app/signals/page.tsx",
  "src/app/evidence/page.tsx",
  "src/app/ai-research/page.tsx",
  "src/app/pipeline/page.tsx",
  "src/app/routing/page.tsx",
  "src/app/sales-assistant/page.tsx",
  "src/app/integrations/hubspot/page.tsx",
  "src/app/integrations/slack/page.tsx",
  "src/app/automation/page.tsx",
  "src/app/debugger/page.tsx",
  "src/app/health/page.tsx",
  "src/app/settings/page.tsx",
  "src/app/users/page.tsx",
  "src/app/audit-logs/page.tsx",
];

for (const rel of REQUIRED_PAGES) {
  const full = path.join(FRONTEND_DIR, rel);
  assert.ok(fs.existsSync(full), `Missing required page: ${rel}`);
  const src = fs.readFileSync(full, "utf-8");
  assert.ok(src.includes("export default function"), `Missing default export in ${rel}`);
}

console.log(`PASS: All ${REQUIRED_PAGES.length} frontend pages and configs verified.`);

assert.ok(fs.existsSync(path.join(FRONTEND_DIR, "src/components/theme/ThemeProvider.tsx")), "Missing ThemeProvider");
const css = fs.readFileSync(path.join(FRONTEND_DIR, "src/app/globals.css"), "utf-8");
assert.ok(css.includes("--bg-app") && css.includes(".dark"), "Missing light/dark design tokens in globals.css");
