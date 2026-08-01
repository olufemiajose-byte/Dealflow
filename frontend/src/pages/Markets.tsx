// Pillar one: Select Markets. County research for land (Go Land), market
// notes and buy box for everyone.
import { useEffect, useState } from "react";
import { api } from "../api";
import { useSession } from "../store";

export default function Markets() {
  const { flags, profile, toast, refresh } = useSession();
  const modules = new Set(flags.modules || []);
  const [county, setCounty] = useState("");
  const [state, setState] = useState("");
  const [audit, setAudit] = useState<any>(null);
  const [busy, setBusy] = useState(false);
  const [buyBox, setBuyBox] = useState<string>("");

  useEffect(() => {
    setBuyBox(JSON.stringify(profile?.buy_box || {
      counties: [], min_acreage: 1, max_price: 100000,
      target_offer_pct: 0.45, max_days_on_market: 180,
    }, null, 2));
  }, [profile]);

  async function runAudit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    try {
      setAudit(await api.post("/api/ai/county-research", { county, state }));
    } catch (e: any) {
      toast(e.message);
    }
    setBusy(false);
  }

  async function saveBuyBox() {
    try {
      const parsed = JSON.parse(buyBox);
      await api.patch("/api/org/profile", { buy_box: parsed });
      await refresh();
      toast("Buy box saved. Matches will surface in your briefing.");
    } catch (e: any) {
      toast(`Check the JSON: ${e.message}`);
    }
  }

  return (
    <div>
      <div className="page-head">
        <div>
          <h1>{(flags.pillars as any)?.select_markets?.label || "Select Markets"}</h1>
          <div className="page-sub">Choose the proper markets. Reject slow ones. The buy box drives matches and offer math.</div>
        </div>
      </div>

      <div className="grid grid-2">
        {modules.has("county_research") ? (
          <div className="card">
            <h3 style={{ marginBottom: 10 }}>County research</h3>
            <form onSubmit={runAudit} style={{ display: "flex", gap: 8, marginBottom: 14 }}>
              <input placeholder="County" value={county} onChange={(e) => setCounty(e.target.value)} required />
              <input placeholder="ST" maxLength={2} style={{ width: 70 }} value={state} onChange={(e) => setState(e.target.value)} required />
              <button className="primary" disabled={busy}>{busy ? "Auditing." : "Go Land"}</button>
            </form>
            {audit && (
              <div style={{ fontSize: 13.5 }}>
                <div style={{ display: "flex", gap: 8, marginBottom: 10, flexWrap: "wrap" }}>
                  <span className={`pill ${audit.verdict === "pass" ? "red" : audit.verdict === "conditional" ? "amber" : ""}`}>
                    {audit.verdict}
                  </span>
                  <span className="pill dim">target {audit.acquisition_target_pct}% of market</span>
                  <span className="pill dim">{audit.archetype_label}</span>
                </div>
                {audit.market && (
                  <div style={{ display: "grid", gridTemplateColumns: "auto 1fr", gap: "3px 14px", color: "var(--text-dim)", marginBottom: 10 }}>
                    <span>Median DOM</span><span>{audit.market.median_days_on_market} days</span>
                    <span>PPA under 5ac</span><span>${Number(audit.market.median_ppa_under_5ac).toLocaleString()}</span>
                    <span>PPA 5 to 20ac</span><span>${Number(audit.market.median_ppa_5_to_20ac).toLocaleString()}</span>
                    <span>PPA over 20ac</span><span>${Number(audit.market.median_ppa_over_20ac).toLocaleString()}</span>
                  </div>
                )}
                <p style={{ color: "var(--text-dim)", whiteSpace: "pre-wrap" }}>{audit.narrative}</p>
                <p style={{ marginTop: 10, fontSize: 12.5, color: "var(--text-faint)" }}>
                  Saved to your knowledge layer. The next campaign in this county starts from intelligence, not zero.
                </p>
              </div>
            )}
          </div>
        ) : (
          <div className="card">
            <h3 style={{ marginBottom: 10 }}>Markets on file</h3>
            {(profile?.markets || []).map((m: string, i: number) => (
              <div key={i} style={{ padding: "7px 0", borderBottom: "1px solid var(--border)" }}>{m}</div>
            ))}
            {(profile?.markets || []).length === 0 && <div className="empty">No markets on file yet. Tell your COO where you operate.</div>}
          </div>
        )}

        <div className="card">
          <h3 style={{ marginBottom: 10 }}>Buy box</h3>
          <p style={{ color: "var(--text-dim)", fontSize: 13, marginBottom: 10 }}>
            Your acquisition criteria, as data. New properties that match surface in the morning briefing.
          </p>
          <textarea rows={10} value={buyBox} onChange={(e) => setBuyBox(e.target.value)} style={{ fontFamily: "monospace", fontSize: 12.5 }} />
          <button className="primary" style={{ marginTop: 10 }} onClick={saveBuyBox}>Save buy box</button>
        </div>
      </div>
    </div>
  );
}
