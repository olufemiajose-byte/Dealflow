import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

const frontendRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");

test("signed-in navigation is Intelligence, Work, Connections, Academy, Network, Membership", () => {
  const appSrc = fs.readFileSync(path.join(frontendRoot, "src/App.tsx"), "utf8");
  const layoutSrc = fs.readFileSync(path.join(frontendRoot, "src/components/Layout.tsx"), "utf8");
  assert.match(appSrc, /<Route path="\/" element=\{<AgentWorkspace \/>\} \/>/);
  assert.match(appSrc, /path="\/work"/);
  assert.match(appSrc, /path="\/connections"/);
  assert.match(appSrc, /path="\/academy"/);
  assert.match(appSrc, /path="\/network"/);
  assert.match(appSrc, /path="\/membership"/);
  assert.match(layoutSrc, /Intelligence/);
  assert.match(layoutSrc, /Connections/);
  const connectionsSrc = fs.readFileSync(path.join(frontendRoot, "src/pages/Connections.tsx"), "utf8");
  const workSrc = fs.readFileSync(path.join(frontendRoot, "src/pages/Work.tsx"), "utf8");
  const academySrc = fs.readFileSync(path.join(frontendRoot, "src/pages/Academy.tsx"), "utf8");
  assert.match(connectionsSrc, /Finance/);
  assert.match(connectionsSrc, /Pipedream/);
  assert.match(workSrc, /Heartbeat|Autonomous Routines|Proactivity/);
  assert.match(academySrc, /Run on my business/);
  assert.doesNotMatch(layoutSrc, /COO Workspace/);
  assert.doesNotMatch(layoutSrc, /to="\/dashboard"/);
  assert.doesNotMatch(layoutSrc, /className="sidebar"/);
});

test("Connections catalog and drawer render inline provider logos", () => {
  const connectionsSrc = fs.readFileSync(path.join(frontendRoot, "src/pages/Connections.tsx"), "utf8");
  const logoSrc = fs.readFileSync(path.join(frontendRoot, "src/components/ProviderLogo.tsx"), "utf8");
  const css = fs.readFileSync(path.join(frontendRoot, "src/theme.css"), "utf8");
  const providers = [
    "stripe", "quickbooks", "xero", "whop", "hubspot", "gohighlevel", "close", "salesforce",
    "meta_ads", "google_ads", "ga4", "posthog", "gmail", "outlook", "slack", "twilio",
    "google_drive", "notion", "google_calendar", "calendly", "pipedream", "composio",
  ];
  assert.match(connectionsSrc, /import ProviderLogo from "\.\.\/components\/ProviderLogo"/);
  assert.match(connectionsSrc, /<ProviderLogo provider=\{c\.provider\} badge \/>/);
  assert.match(connectionsSrc, /<ProviderLogo provider=\{open\.provider\} badge \/>/);
  assert.match(connectionsSrc, /<ProviderLogo provider="pipedream" size=\{16\} \/>/);
  assert.match(connectionsSrc, /<ProviderLogo provider="composio" size=\{16\} \/>/);
  for (const id of providers) {
    assert.match(logoSrc, new RegExp(`["']${id}["']`));
  }
  assert.match(logoSrc, /<svg/);
  assert.doesNotMatch(logoSrc, /https?:\/\//);
  assert.match(css, /\.provider-logo-badge/);
  assert.match(css, /width:\s*38px/);
  assert.match(css, /height:\s*38px/);
  assert.match(css, /background:\s*#161618/);
});

test("public funnel routes exist without requiring a session", () => {
  const appSrc = fs.readFileSync(path.join(frontendRoot, "src/App.tsx"), "utf8");
  assert.match(appSrc, /path="\/diagnostic"/);
  assert.match(appSrc, /path="\/apply"/);
  assert.match(appSrc, /path="\/webinar"/);
  assert.match(appSrc, /path="\/briefing"/);
  assert.match(appSrc, /path="\/login"/);
  assert.match(appSrc, /path="\/for\/:industry"/);
});

test("landing is a luxury editorial conversion page with industry demo switcher", () => {
  const landing = fs.readFileSync(path.join(frontendRoot, "src/pages/Landing.tsx"), "utf8");
  assert.match(landing, /The private operating partner for owners who already run at scale/);
  assert.match(landing, /PRIVATE MEMBERSHIP · \$1,000 \/ MONTH|Private membership · \$1,000 \/ month/);
  assert.match(landing, /7- and 8-figure/);
  assert.match(landing, /Apply for Membership/);
  assert.match(landing, /90-Day Plan/);
  assert.match(landing, /Build your 90-day scaling plan/);
  assert.match(landing, /funnel-hero-vsl/);
  assert.match(landing, /layout="hero"/);
  assert.doesNotMatch(landing, /\bfree\b/i);
  assert.doesNotMatch(landing, />Diagnostic</);
  assert.doesNotMatch(landing, /Run free diagnostic|Public diagnostic/);
  assert.doesNotMatch(landing, /ChatGPT|Claude|Not another AI tool|intelligent partner/i);
  assert.match(landing, /concierge-tabs|Industry preview/);
  assert.match(landing, /Roofing/);
  assert.match(landing, /Agency/);
  assert.match(landing, /Real Estate/);
  assert.match(landing, /Advisory/);
  assert.match(landing, /Sample preview/);
  assert.match(landing, /View evidence/);
  assert.match(landing, /Ask about the company/);
  assert.match(landing, /Membership/);
  assert.match(landing, /Straight talk &(?:amp;)? disclaimer/);
  assert.match(landing, /The work of the house/);
  assert.match(landing, /Private counsel/);
  assert.match(landing, /Daily Heartbeat|Autonomous Heartbeat/);
  assert.match(landing, /Admission by application/);
  assert.match(landing, /What the principal receives on admission/);
  assert.match(landing, /A partner for the company, not another window to query/);
  assert.match(landing, /A partner that already knows the company/);
  assert.match(landing, /Two memberships\. One standard of work/);
  assert.match(landing, /Founding 100/);
  assert.match(landing, /Private Membership/);
  assert.match(landing, /Portfolio &amp; Institutional|Portfolio & Institutional/);
  assert.match(landing, /\$3,500/);
  assert.match(landing, /\/apply\?tier=portfolio/);
  assert.match(landing, /If the company is already serious, the next step is admission/);
  assert.match(landing, /Understand/);
  assert.match(landing, /Carry out the work/);
  assert.match(landing, /ProviderLogo/);
  assert.match(landing, /1,000\+ tools your team already runs on|1,000\+/);
  assert.match(landing, /\$1,000/);
  assert.match(landing, /FAQ|Frequently asked|executive FAQs|Executive FAQs|Straight answers/);
  assert.match(landing, /Sam Okonkwo/);
  assert.match(landing, /thinks like a CFO, sales director, and operator all at once/);
  assert.match(landing, /funnelMedia|FunnelVideoSlot|Watch how DealFlow works in 3 minutes/);
  assert.match(landing, /IcebergGraphic|gfx-iceberg/);
  assert.doesNotMatch(landing, /9 executive lenses/);
  assert.doesNotMatch(landing, /Pipedream|Composio|sandboxed Python|normalized finance|telemetry|materiality|CEO\/CFO\/CRO\/CMO\/COO lenses/);
  assert.match(landing, /named CSM|Named Human CSM|customer-success/i);
  assert.doesNotMatch(landing, /The signed-in product is a chat workspace/);
  assert.doesNotMatch(landing, /testimonial|only 3 spots|limited seats/i);
});

test("diagnostic, briefing, apply, and login follow the private-membership flow", () => {
  const diagnostic = fs.readFileSync(path.join(frontendRoot, "src/pages/Diagnostic.tsx"), "utf8");
  const briefing = fs.readFileSync(path.join(frontendRoot, "src/pages/Webinar.tsx"), "utf8");
  const apply = fs.readFileSync(path.join(frontendRoot, "src/pages/Apply.tsx"), "utf8");
  const login = fs.readFileSync(path.join(frontendRoot, "src/pages/Login.tsx"), "utf8");
  const appSrc = fs.readFileSync(path.join(frontendRoot, "src/App.tsx"), "utf8");
  const academy = fs.readFileSync(path.join(frontendRoot, "src/pages/Academy.tsx"), "utf8");

  assert.match(diagnostic, /primary objective|Primary objective/i);
  assert.match(diagnostic, /top constraint|Top constraint/i);
  assert.match(diagnostic, /What public pages already show|Verified Public Observations/);
  assert.match(diagnostic, /Possible reasons worth checking|Hypotheses Worth Investigating/);
  assert.match(diagnostic, /Private numbers still needed|Missing Private Data/);
  assert.match(diagnostic, /Where to look first|Prioritized Opportunities/);
  assert.match(diagnostic, /diagnostic-split/);
  assert.match(diagnostic, /\/briefing/);
  assert.match(diagnostic, /90-Day Scaling Plan/);
  assert.match(diagnostic, /Apply for Membership/);
  assert.match(diagnostic, /Watch 4-industry briefing/);
  assert.doesNotMatch(diagnostic, /\bfree\b/i);
  assert.doesNotMatch(diagnostic, /Public diagnostic|Run diagnostic|Run another diagnostic|Diagnostic complete/);

  assert.match(briefing, /How to put a real operating partner into your business|How to install an AI executive team into your business/i);
  assert.match(briefing, /simulation|Sample preview/i);
  assert.match(briefing, /Roofing/);
  assert.match(briefing, /Apply for Membership/);
  assert.match(briefing, /\/diagnostic/);
  assert.doesNotMatch(briefing, /\bfree\b/i);
  assert.doesNotMatch(briefing, /Run free diagnostic/);

  assert.match(apply, /localStorage/);
  assert.match(apply, /30-Day Implementation Brief/);
  assert.match(apply, /Proceed to \$1,000\/mo Enrollment/);
  assert.match(apply, /\/api\/membership\/checkout/);
  assert.match(apply, /plan_Lqw2ejcMvo7HG/);
  assert.match(apply, /useSearchParams/);
  assert.match(apply, /tier=portfolio|portfolio/);
  assert.match(apply, /01/);
  assert.match(apply, /Operating Fit/);
  assert.match(apply, /data-use|Data is used/i);
  assert.doesNotMatch(apply, /\bfree\b/i);
  assert.doesNotMatch(apply, /diagnostic/i);

  assert.match(login, /Member access/);
  assert.match(login, /Enter sample workspace \(Meridian Advisory\)/);
  assert.match(login, /\/apply/);
  assert.match(appSrc, /path="\/intelligence"/);
  assert.match(academy, /\/intelligence/);
});

test("workspace data mode labels stay honest for sample, csv, and live", () => {
  const connectionsSrc = fs.readFileSync(path.join(frontendRoot, "src/pages/Connections.tsx"), "utf8");
  const workSrc = fs.readFileSync(path.join(frontendRoot, "src/pages/Work.tsx"), "utf8");
  const workspace = fs.readFileSync(path.join(frontendRoot, "src/pages/AgentWorkspace.tsx"), "utf8");
  assert.match(connectionsSrc, /CSV snapshot/);
  assert.match(connectionsSrc, /No live records/);
  assert.match(workSrc, /CSV snapshot/);
  assert.match(workspace, /CSV snapshot/);
  assert.match(workspace, /No live records connected/);
  assert.match(workspace, /Threshold crossed/);
  assert.match(workspace, /Estimated exposure/);
  assert.match(workspace, /Number\(finding\.impact_high \|\| finding\.impact_low \|\| 0\) > 0/);
  assert.doesNotMatch(connectionsSrc, /Imported snapshot/);
});

test("Intelligence and Work surface proactive Heartbeat, triggers, and Prompt-11 brief", () => {
  const workspace = fs.readFileSync(path.join(frontendRoot, "src/pages/AgentWorkspace.tsx"), "utf8");
  const workSrc = fs.readFileSync(path.join(frontendRoot, "src/pages/Work.tsx"), "utf8");
  assert.match(workspace, /Heartbeat active/);
  assert.match(workspace, /Proactive Briefings/);
  assert.match(workspace, /Surfaced by/);
  assert.match(workspace, /Proactive call brief|Escalation log/);
  assert.match(workSrc, /Proactivity/);
  assert.match(workSrc, /Evaluate triggers now/);
  assert.match(workSrc, /Collections drop/);
  assert.match(workSrc, /Preview proactive call/);
  assert.match(workSrc, /Approve & execute/);
  assert.match(workSrc, /Defer to CSM/);
  assert.match(workSrc, /Dismiss \/ snooze/);
});
