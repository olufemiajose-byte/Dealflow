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
  assert.match(landing, /An intelligent partner for your entire business/);
  assert.match(landing, /Run a public diagnostic/);
  assert.match(landing, /Apply for membership/);
  assert.match(landing, /Industry Demo Switcher|industry-switcher/);
  assert.match(landing, /Roofing/);
  assert.match(landing, /Agency/);
  assert.match(landing, /Real Estate \/ Land Investing|Land Investing/);
  assert.match(landing, /Professional Services/);
  assert.match(landing, /Understand/);
  assert.match(landing, /Implement/);
  assert.match(landing, /Develop/);
  assert.match(landing, /Connect/);
  assert.match(landing, /ProviderLogo/);
  assert.match(landing, /\$1,000/);
  assert.match(landing, /FAQ|Frequently asked/);
  assert.match(landing, /Named CSM|customer-success/);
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
  assert.match(diagnostic, /Verified public observations/);
  assert.match(diagnostic, /Hypotheses worth investigating/);
  assert.match(diagnostic, /Missing private data/);
  assert.match(diagnostic, /Personalized opportunities/);
  assert.match(diagnostic, /\/briefing/);

  assert.match(briefing, /How to Install an AI Executive Team Into Your Business|How to install an AI executive team into your business/i);
  assert.match(briefing, /simulation/i);
  assert.match(briefing, /Roofing/);
  assert.match(briefing, /Apply/);

  assert.match(apply, /localStorage/);
  assert.match(apply, /implementation brief|Implementation brief/i);
  assert.match(apply, /data-use|Data is used/i);

  assert.match(login, /Member access/);
  assert.match(login, /Enter sample workspace \(Meridian Advisory\)/);
  assert.match(login, /\/apply/);
  assert.match(appSrc, /path="\/intelligence"/);
  assert.match(academy, /\/intelligence/);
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
  assert.match(workSrc, /Real Event Triggers/);
  assert.match(workSrc, /Preview proactive call/);
  assert.match(workSrc, /Approve & execute/);
  assert.match(workSrc, /Defer to CSM/);
  assert.match(workSrc, /Dismiss \/ snooze/);
});
