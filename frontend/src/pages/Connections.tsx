import { useEffect, useMemo, useState } from "react";
import { api } from "../api";
import ProviderLogo from "../components/ProviderLogo";
import { useSession } from "../store";

const CATEGORIES = ["All", "Finance", "CRM", "Ads", "Analytics", "Comms", "Productivity"];

export default function Connections() {
  const { toast } = useSession();
  const [data, setData] = useState<any>(null);
  const [category, setCategory] = useState("All");
  const [open, setOpen] = useState<any>(null);
  const [apiKey, setApiKey] = useState("");
  const [accountSid, setAccountSid] = useState("");
  const [csvText, setCsvText] = useState("");
  const [csvName, setCsvName] = useState("snapshot.csv");
  const [busy, setBusy] = useState(false);

  const load = () => api.get("/api/connections").then(setData).catch((e) => toast(e.message));
  useEffect(() => { load(); }, []);
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") setOpen(null); };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const rows = useMemo(() => {
    const list = data?.connections || [];
    if (category === "All") return list;
    return list.filter((c: any) => c.category === category);
  }, [data, category]);

  async function openDrawer(provider: string) {
    try {
      setOpen(await api.get(`/api/connections/${provider}`));
      setApiKey("");
    } catch (e: any) {
      toast(e.message);
    }
  }

  async function startOauth(adapter?: string) {
    if (!open) return;
    setBusy(true);
    try {
      const res = adapter
        ? await api.post(`/api/connections/${open.provider}/adapter/start`, { adapter })
        : await api.post(`/api/connections/${open.provider}/oauth/start`);
      if (!res.ok) {
        toast(res.message || "OAuth is not configured on this host.");
        setOpen({ ...open, oauth_setup: res });
      } else if (res.authorize_url) {
        window.location.href = res.authorize_url;
      }
    } catch (e: any) {
      toast(e.message);
    }
    setBusy(false);
  }

  async function connectKey() {
    if (!open) return;
    setBusy(true);
    try {
      const res = await api.post(`/api/connections/${open.provider}/connect-key`, {
        api_key: apiKey,
        account_sid: accountSid || undefined,
      });
      setOpen(res);
      toast("Credential verified and stored encrypted.");
      load();
    } catch (e: any) {
      toast(e.message);
    }
    setBusy(false);
  }

  async function savePermissions() {
    if (!open) return;
    const res = await api.post(`/api/connections/${open.provider}/permissions`, open.permissions || {});
    setOpen(res);
    toast("Permissions updated.");
  }

  async function syncNow() {
    if (!open) return;
    setBusy(true);
    try {
      const res = await api.post(`/api/connections/${open.provider}/sync`);
      toast(`Synced ${res.synced_record_count} records.`);
      setOpen(await api.get(`/api/connections/${open.provider}`));
      load();
    } catch (e: any) {
      toast(e.message);
    }
    setBusy(false);
  }

  async function disconnect() {
    if (!open) return;
    setOpen(await api.post(`/api/connections/${open.provider}/disconnect`));
    toast("Disconnected and revoked.");
    load();
  }

  async function importCsv() {
    setBusy(true);
    try {
      const res = await api.post("/api/connections/import-csv", { filename: csvName, content: csvText });
      toast(`Imported ${res.inserted} rows. ${res.duplicates} duplicates skipped.`);
      load();
    } catch (e: any) {
      toast(e.message);
    }
    setBusy(false);
  }

  if (!data) return <div className="empty">Loading connections.</div>;

  return (
    <div>
      <div className="page-head">
        <div>
          <h1>Connections</h1>
          <div className="page-sub">Authorize finance, CRM, ads, analytics, communications, and productivity systems. Authentication is never simulated.</div>
        </div>
        <span className={`pill ${data.data_mode === "sample" ? "amber" : ""}`}>
          {data.data_mode === "sample" ? "Sample workspace data" : data.data_mode === "csv" || data.data_mode === "imported" ? "CSV snapshot" : data.data_mode === "live" ? "Live workspace" : "No live records"}
        </span>
      </div>

      <section className="platform-block">
        <h2>Import CSV / Snapshot</h2>
        <p className="page-sub">Upload Stripe, CRM, ads, or P&L rows. DealFlow maps them into source records with provenance and idempotency.</p>
        <div className="connect-import">
          <input value={csvName} onChange={(e) => setCsvName(e.target.value)} aria-label="CSV filename" />
          <textarea rows={4} value={csvText} onChange={(e) => setCsvText(e.target.value)} placeholder="Paste CSV with a header row" />
          <button className="primary small" disabled={busy || !csvText.trim()} onClick={importCsv}>Import CSV / Snapshot</button>
        </div>
      </section>

      <div className="filter-pills">
        {CATEGORIES.map((c) => (
          <button key={c} type="button" className={`suggest-pill${category === c ? " on" : ""}`} onClick={() => setCategory(c)}>{c}</button>
        ))}
      </div>

      <div className="platform-stack">
        {rows.map((c: any) => (
          <div key={c.id || c.provider} className="platform-row">
            <div className="platform-row-main">
              <ProviderLogo provider={c.provider} badge />
              <div>
                <strong>{c.display_name}</strong>
                <p className="page-sub">{c.category} · {(c.auth_modes || []).join(" · ")}</p>
                <p>{c.detail}</p>
              </div>
            </div>
            <div className="platform-actions">
              <span className={`pill ${c.status === "connected" ? "" : "dim"}`}>{String(c.status || "").replace("_", " ")}</span>
              <button className="primary small" onClick={() => openDrawer(c.provider)}>
                {c.status === "connected" ? "Manage" : "Connect"}
              </button>
            </div>
          </div>
        ))}
      </div>

      {open && (
        <div className="drawer-backdrop" onClick={() => setOpen(null)}>
          <aside className="connect-drawer" onClick={(e) => e.stopPropagation()} aria-label={`${open.display_name} connection`}>
            <div className="page-head">
              <div className="connect-drawer-brand">
                <ProviderLogo provider={open.provider} badge />
                <div>
                  <h2>{open.display_name}</h2>
                  <p className="page-sub">{open.category}</p>
                </div>
              </div>
              <button className="ghost small" onClick={() => setOpen(null)}>Close</button>
            </div>

            {(open.auth_modes || []).includes("oauth") && (
              <section className="platform-block">
                <h3>OAuth 2.0</h3>
                {open.oauth_ready ? (
                  <button className="primary small" disabled={busy} onClick={() => startOauth()}>Launch OAuth</button>
                ) : (
                  <div>
                    <p>OAuth host credentials are not configured. Required environment variables:</p>
                    <ul>{(open.missing_env || open.oauth_setup?.missing_env || []).map((v: string) => <li key={v}><code>{v}</code></li>)}</ul>
                    <p className="page-sub">Callback URL</p>
                    <code className="copy-line">{open.callback_url}</code>
                    <button className="small" onClick={() => navigator.clipboard.writeText(open.callback_url)}>Copy redirect URI</button>
                  </div>
                )}
              </section>
            )}

            <section className="platform-block">
              <h3>Pipedream Connect / Composio</h3>
              <p className="page-sub">
                Pipedream {open.adapter?.pipedream ? "configured" : "not configured"} · Composio {open.adapter?.composio ? "configured" : "not configured"}
              </p>
              <div className="platform-actions">
                <button className="small adapter-btn" disabled={busy} onClick={() => startOauth("pipedream")}>
                  <ProviderLogo provider="pipedream" size={16} />
                  Connect via Pipedream
                </button>
                <button className="small adapter-btn" disabled={busy} onClick={() => startOauth("composio")}>
                  <ProviderLogo provider="composio" size={16} />
                  Connect via Composio
                </button>
              </div>
              {open.oauth_setup && !open.oauth_setup.ok && (
                <p className="page-sub">{open.oauth_setup.message} Missing: {(open.oauth_setup.missing_env || []).join(", ")}</p>
              )}
            </section>

            {(open.auth_modes || []).includes("api_key") && (
              <section className="platform-block">
                <h3>Direct API key</h3>
                {open.provider === "twilio" && (
                  <input value={accountSid} onChange={(e) => setAccountSid(e.target.value)} placeholder="Twilio Account SID" />
                )}
                <input type="password" value={apiKey} onChange={(e) => setApiKey(e.target.value)} placeholder="Paste live API key or token" />
                <button className="primary small" disabled={busy || apiKey.length < 8} onClick={connectKey}>Verify and connect</button>
              </section>
            )}

            <section className="platform-block">
              <h3>Permissions</h3>
              {["read", "write", "monitor"].map((key) => (
                <label key={key} className="toggle-row">
                  <input
                    type="checkbox"
                    checked={Boolean(open.permissions?.[key])}
                    onChange={(e) => setOpen({ ...open, permissions: { ...open.permissions, [key]: e.target.checked } })}
                  />
                  <span>{key === "write" ? "Write with approval" : key[0].toUpperCase() + key.slice(1)}</span>
                </label>
              ))}
              <button className="small" onClick={savePermissions}>Save permissions</button>
            </section>

            <section className="platform-block">
              <h3>Webhook</h3>
              <p className="page-sub">URL</p>
              <code className="copy-line">{open.webhook_url}</code>
              <p className="page-sub">Signature secret</p>
              <code className="copy-line">{open.webhook_secret}</code>
            </section>

            <div className="platform-actions">
              <button className="primary small" disabled={busy || open.status !== "connected"} onClick={syncNow}>Sync now</button>
              <button className="small" onClick={disconnect}>Disconnect & revoke</button>
            </div>
            <p className="page-sub">Last sync: {open.last_synced_at || "never"} · Records: {open.synced_record_count || 0}</p>
          </aside>
        </div>
      )}
    </div>
  );
}
