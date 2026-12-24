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
  assert.match(workSrc, /Heartbeat|Autonomous Routines/);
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
  assert.match(appSrc, /path="\/for\/:industry"/);
});
