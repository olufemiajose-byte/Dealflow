import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api";
import { useSession } from "../store";

export default function Work() {
  const { toast } = useSession();
  const [data, setData] = useState<any>(null);
  const [openId, setOpenId] = useState<string | null>(null);
  const [detail, setDetail] = useState<any>(null);

  const load = () => api.get("/api/work").then(setData).catch((e) => toast(e.message));
  useEffect(() => { load(); }, []);

  async function openInvestigation(id: string) {
    setOpenId(id);
    setDetail(await api.get(`/api/intelligence/investigations/${id}`));
  }

  async function decide(id: string, decision: "approved" | "rejected") {
    try {
      await api.post(`/api/work/approvals/${id}`, { decision });
      toast(decision === "approved" ? "Approved, executed, and verified." : "Rejected. Nothing was written.");
      load();
      if (openId) openInvestigation(openId);
    } catch (e: any) {
      toast(e.message);
    }
  }

  async function investigate() {
    await api.post("/api/intelligence/investigate", { prompt: "Find the binding constraint" });
    load();
  }

  if (!data) return <div className="empty">Loading work.</div>;

  return (
    <div>
      <div className="page-head">
        <div>
          <h1>Work</h1>
          <div className="page-sub">Investigations, approvals, executions, and verified outcomes.</div>
        </div>
        <button className="primary" onClick={investigate}>Run investigation</button>
      </div>

      <section className="platform-block">
        <h2>Pending approvals</h2>
        {(data.approvals || []).filter((a: any) => a.status === "pending").length === 0 && (
          <div className="empty">No pending approvals.</div>
        )}
        {(data.approvals || []).filter((a: any) => a.status === "pending").map((a: any) => (
          <div key={a.id} className="platform-row">
            <div>
              <strong>{a.action_type.replace(/_/g, " ")}</strong>
              <p>{a.scope}</p>
              <p className="page-sub">{a.consequences}</p>
            </div>
            <div className="platform-actions">
              <button className="primary small" onClick={() => decide(a.id, "approved")}>Approve</button>
              <button className="small" onClick={() => decide(a.id, "rejected")}>Reject</button>
            </div>
          </div>
        ))}
      </section>

      <section className="platform-block">
        <h2>Investigations</h2>
        {(data.investigations || []).map((inv: any) => (
          <button key={inv.id} className="platform-row platform-row-btn" onClick={() => openInvestigation(inv.id)}>
            <div>
              <strong>{inv.title}</strong>
              <p>{inv.finding}</p>
              <p className="page-sub">{inv.created_at ? new Date(inv.created_at).toLocaleString() : ""}</p>
            </div>
            <span className="pill dim">{inv.data_mode === "sample" ? "Sample workspace" : "Live records"}</span>
          </button>
        ))}
        {detail && openId && (
          <div className="platform-detail">
            <h3>Competing hypotheses</h3>
            {(detail.hypotheses || []).map((h: any) => (
              <p key={h.id}><span className="pill dim">{h.status}</span> {h.statement}</p>
            ))}
            <p className="page-sub">
              Estimated pipeline impact: ${Number(detail.impact_low || 0).toLocaleString()}–${Number(detail.impact_high || 0).toLocaleString()}.
              This is recorded pipeline exposure, not collected cash.
            </p>
          </div>
        )}
      </section>

      <section className="platform-block">
        <h2>Execution history</h2>
        {(data.executions || []).length === 0 && <div className="empty">No executions yet.</div>}
        {(data.executions || []).map((ex: any) => (
          <div key={ex.id} className="platform-row">
            <div>
              <strong>{ex.status}</strong>
              <p>{ex.verification_notes || "Verification pending."}</p>
            </div>
            <span className={`pill ${ex.verified ? "" : "amber"}`}>{ex.verified ? "Verified" : "Unverified"}</span>
          </div>
        ))}
      </section>

      <section className="platform-block">
        <h2>Operating modules</h2>
        <p className="page-sub">Existing pipeline, contacts, documents, and market tools remain available.</p>
        <div className="ws-chip-links">
          <Link to="/pipeline" className="pill dim">Pipeline</Link>
          <Link to="/contacts" className="pill dim">Contacts</Link>
          <Link to="/documents" className="pill dim">Documents</Link>
          <Link to="/dashboard" className="pill dim">Dashboard</Link>
          <Link to="/markets" className="pill dim">Markets</Link>
          <Link to="/map" className="pill dim">Map</Link>
        </div>
      </section>
    </div>
  );
}
