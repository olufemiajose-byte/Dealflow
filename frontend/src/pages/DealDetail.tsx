// The deal record. The heartbeat lives at the top: score, owner,
// probability, next action. Tasks, notes, documents, activities below.
import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { api, downloadPdf } from "../api";
import { useSession } from "../store";

export default function DealDetail() {
  const { id } = useParams();
  const nav = useNavigate();
  const { flags, toast } = useSession();
  const [deal, setDeal] = useState<any>(null);
  const [templates, setTemplates] = useState<any[]>([]);
  const [note, setNote] = useState("");
  const [taskTitle, setTaskTitle] = useState("");
  const [uw, setUw] = useState<any>(null);
  const [uwBusy, setUwBusy] = useState(false);
  const [docView, setDocView] = useState<any>(null);

  const labels = flags.stage_labels || {};
  const stages: string[] = flags.pipeline_stages || [];

  const load = () => api.get(`/api/deals/${id}`).then(setDeal).catch((e) => toast(e.message));
  useEffect(() => {
    load();
    api.get("/api/templates").then(setTemplates).catch(() => {});
  }, [id]);

  if (!deal) return <div className="empty">Loading.</div>;

  async function patch(data: any) {
    try {
      const updated = await api.patch(`/api/deals/${id}`, data);
      setDeal((d: any) => ({ ...d, ...updated }));
    } catch (e: any) {
      toast(`Failed: ${e.message}`);
    }
  }

  async function underwrite() {
    setUwBusy(true);
    setUw(null);
    try {
      setUw(await api.post("/api/ai/underwrite", { deal_id: id, inputs: {} }));
    } catch (e: any) {
      toast(e.message);
    }
    setUwBusy(false);
  }

  async function generateDoc(templateId: string) {
    try {
      await api.post("/api/documents/generate", { template_id: templateId, deal_id: id });
      toast("Document generated and saved to the deal.");
      load();
    } catch (e: any) {
      toast(e.message);
    }
  }

  const roleTemplates = templates.filter(
    (t) => t.role_key === deal.role_context || t.org_id
  );

  return (
    <div>
      <div className="page-head">
        <div>
          <button className="ghost small" onClick={() => nav(-1)}>Back</button>
          <h1 style={{ marginTop: 6 }}>{deal.title}</h1>
          <div className="page-sub">
            {deal.property?.address ? `${deal.property.address}, ${deal.property.county || ""} ${deal.property.state || ""}` : "No property attached"}
            {deal.contact ? ` · ${deal.contact.first_name} ${deal.contact.last_name}` : ""}
          </div>
        </div>
        <select
          value={deal.stage}
          onChange={(e) => api.post(`/api/deals/${id}/move`, { stage: e.target.value }).then(load)}
          style={{ width: 200 }}
        >
          {[...new Set([...stages, "closed_lost", "filtered_out", deal.stage])].map((s) => (
            <option key={s} value={s}>{(labels as any)[s] || s}</option>
          ))}
        </select>
      </div>

      {/* The heartbeat */}
      <div className="grid grid-4" style={{ marginBottom: 18 }}>
        <div className="card">
          <div className="stat-label">Score</div>
          <input
            type="number" min={0} max={100} defaultValue={deal.score}
            onBlur={(e) => patch({ score: Number(e.target.value) })}
            style={{ fontSize: 22, fontWeight: 800, background: "transparent", border: "none", padding: 0 }}
          />
        </div>
        <div className="card">
          <div className="stat-label">Probability</div>
          <input
            type="number" min={0} max={1} step={0.05} defaultValue={deal.probability}
            onBlur={(e) => patch({ probability: Number(e.target.value) })}
            style={{ fontSize: 22, fontWeight: 800, background: "transparent", border: "none", padding: 0 }}
          />
        </div>
        <div className="card">
          <div className="stat-label">Value</div>
          <input
            type="number" min={0} defaultValue={deal.value || ""} placeholder="0"
            onBlur={(e) => patch({ value: e.target.value ? Number(e.target.value) : null })}
            style={{ fontSize: 22, fontWeight: 800, background: "transparent", border: "none", padding: 0 }}
          />
        </div>
        <div className="card">
          <div className="stat-label">Owner</div>
          <div style={{ fontSize: 16, fontWeight: 700, marginTop: 6 }}>{deal.owner_name}</div>
        </div>
      </div>

      <div className="card" style={{ marginBottom: 18, borderColor: !deal.next_action || !deal.next_action_due ? "var(--red)" : undefined }}>
        <div style={{ display: "flex", gap: 12, alignItems: "flex-end", flexWrap: "wrap" }}>
          <div style={{ flex: 2, minWidth: 220 }}>
            <label>Next action</label>
            <input defaultValue={deal.next_action || ""} onBlur={(e) => patch({ next_action: e.target.value })} />
          </div>
          <div style={{ flex: 1, minWidth: 150 }}>
            <label>Due</label>
            <input type="date" defaultValue={deal.next_action_due || ""} onBlur={(e) => patch({ next_action_due: e.target.value || null })} />
          </div>
        </div>
        {(!deal.next_action || !deal.next_action_due) && (
          <div className="deal-defect" style={{ marginTop: 8 }}>
            Heartbeat defect. Every deal carries a next action with a due date.
          </div>
        )}
      </div>

      <div className="grid grid-2">
        <div>
          <div className="card" style={{ marginBottom: 14 }}>
            <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 10 }}>
              <h3>Underwriting</h3>
              <button className="small" onClick={underwrite} disabled={uwBusy}>
                {uwBusy ? "Running." : "Run AI underwrite"}
              </button>
            </div>
            {uw ? (
              <div style={{ fontSize: 13.5 }}>
                {uw.comps_source === "demo" && (
                  <p style={{ color: "var(--amber)", marginBottom: 10 }}>
                    Demo data. Comparable sales and offer estimates are simulated.
                  </p>
                )}
                {uw.recommended_offer !== undefined && (
                  <div style={{ display: "flex", gap: 22, marginBottom: 10 }}>
                    <div><div className="stat-label">Offer</div><div className="stat-value em" style={{ fontSize: 21 }}>${Number(uw.recommended_offer).toLocaleString()}</div></div>
                    <div><div className="stat-label">Market est</div><div className="stat-value" style={{ fontSize: 21 }}>${Number(uw.market_value_estimate).toLocaleString()}</div></div>
                    <div><div className="stat-label">Spread</div><div className="stat-value" style={{ fontSize: 21 }}>${Number(uw.projected_spread).toLocaleString()}</div></div>
                  </div>
                )}
                {(uw.flags || []).map((f: string, i: number) => (
                  <div key={i} style={{ color: "var(--amber)", marginBottom: 4 }}>{f}</div>
                ))}
                <p style={{ color: "var(--text-dim)", marginTop: 8 }}>{uw.ai_analysis}</p>
              </div>
            ) : (
              <div className="empty">Comps, offer math, and the flags that protect capital.</div>
            )}
          </div>

          <div className="card" style={{ marginBottom: 14 }}>
            <h3 style={{ marginBottom: 10 }}>Tasks</h3>
            {(deal.tasks || []).map((t: any) => (
              <div key={t.id} style={{ display: "flex", gap: 10, alignItems: "center", padding: "6px 0", borderBottom: "1px solid var(--border)" }}>
                <input
                  type="checkbox" checked={t.done} style={{ width: 16 }}
                  onChange={() => api.patch(`/api/tasks/${t.id}`, { done: !t.done }).then(load)}
                />
                <span style={{ textDecoration: t.done ? "line-through" : "none", color: t.done ? "var(--text-faint)" : "inherit", fontSize: 13.5 }}>
                  {t.title}
                </span>
                <span style={{ marginLeft: "auto", fontSize: 12, color: "var(--text-faint)" }}>
                  {t.source !== "user" && <span className="pill dim" style={{ marginRight: 6 }}>{t.source}</span>}
                  {t.due_date ? new Date(t.due_date).toLocaleDateString(undefined, { month: "short", day: "numeric" }) : ""}
                </span>
              </div>
            ))}
            <div style={{ display: "flex", gap: 8, marginTop: 10 }}>
              <input
                placeholder="Add a task" value={taskTitle}
                onChange={(e) => setTaskTitle(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "Enter" && taskTitle.trim()) {
                    api.post("/api/tasks", { title: taskTitle, deal_id: id }).then(() => { setTaskTitle(""); load(); });
                  }
                }}
              />
            </div>
          </div>

          <div className="card">
            <h3 style={{ marginBottom: 10 }}>Notes</h3>
            {(deal.notes || []).map((n: any) => (
              <div key={n.id} style={{ padding: "8px 0", borderBottom: "1px solid var(--border)", fontSize: 13.5 }}>
                <div>{n.body}</div>
                <div style={{ color: "var(--text-faint)", fontSize: 11.5, marginTop: 3 }}>{new Date(n.created_at).toLocaleString()}</div>
              </div>
            ))}
            <textarea
              placeholder="Write a note. Enter to save." value={note} rows={2}
              style={{ marginTop: 10 }}
              onChange={(e) => setNote(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter" && !e.shiftKey && note.trim()) {
                  e.preventDefault();
                  api.post("/api/notes", { body: note, deal_id: id }).then(() => { setNote(""); load(); });
                }
              }}
            />
          </div>
        </div>

        <div>
          <div className="card" style={{ marginBottom: 14 }}>
            <h3 style={{ marginBottom: 10 }}>Documents</h3>
            {(deal.documents || []).map((doc: any) => (
              <div key={doc.id} style={{ display: "flex", gap: 8, alignItems: "center", padding: "6px 0", borderBottom: "1px solid var(--border)", fontSize: 13.5 }}>
                <span>{doc.title}</span>
                {doc.generated && <span className="pill dim">generated</span>}
                <span style={{ marginLeft: "auto", display: "flex", gap: 6 }}>
                  <button className="ghost small" onClick={() => api.get(`/api/documents/${doc.id}`).then(setDocView)}>View</button>
                  <button className="ghost small" onClick={() => downloadPdf(`/api/documents/${doc.id}/pdf`, `${doc.title}.pdf`)}>PDF</button>
                </span>
              </div>
            ))}
            {roleTemplates.length > 0 && (
              <div style={{ marginTop: 12 }}>
                <label>Generate from template</label>
                <div style={{ display: "flex", flexWrap: "wrap", gap: 8 }}>
                  {roleTemplates.map((t) => (
                    <button key={t.id} className="small" onClick={() => generateDoc(t.id)}>{t.title}</button>
                  ))}
                </div>
              </div>
            )}
          </div>

          {deal.property && (
            <div className="card" style={{ marginBottom: 14 }}>
              <h3 style={{ marginBottom: 10 }}>Property</h3>
              <div style={{ fontSize: 13.5, display: "grid", gridTemplateColumns: "1fr 1fr", gap: 6 }}>
                <span style={{ color: "var(--text-dim)" }}>APN</span><span>{deal.property.apn || "n/a"}</span>
                <span style={{ color: "var(--text-dim)" }}>Acreage</span><span>{deal.property.acreage ?? "n/a"}</span>
                <span style={{ color: "var(--text-dim)" }}>Owner</span><span>{deal.property.owner_name || "n/a"}</span>
                <span style={{ color: "var(--text-dim)" }}>Assessed</span><span>{deal.property.assessed_value ? `$${Number(deal.property.assessed_value).toLocaleString()}` : "n/a"}</span>
                <span style={{ color: "var(--text-dim)" }}>Flood zone</span><span>{deal.property.flood_zone || "n/a"}</span>
                <span style={{ color: "var(--text-dim)" }}>Slope</span><span>{deal.property.slope_flag || "n/a"}</span>
              </div>
            </div>
          )}

          <div className="card">
            <h3 style={{ marginBottom: 10 }}>Activity</h3>
            {(deal.activities || []).slice(0, 20).map((a: any) => (
              <div key={a.id} style={{ display: "flex", gap: 8, padding: "5px 0", fontSize: 12.5, color: "var(--text-dim)" }}>
                <span className="pill dim" style={{ minWidth: 84, textAlign: "center" }}>{a.type}</span>
                <span>{a.summary}</span>
                <span style={{ marginLeft: "auto", color: "var(--text-faint)", whiteSpace: "nowrap" }}>
                  {new Date(a.created_at).toLocaleDateString(undefined, { month: "short", day: "numeric" })}
                </span>
              </div>
            ))}
          </div>
        </div>
      </div>

      {docView && (
        <div className="modal-scrim" onClick={() => setDocView(null)}>
          <div className="modal" onClick={(e) => e.stopPropagation()}>
            <h2 style={{ marginBottom: 12 }}>{docView.title}</h2>
            <pre style={{ whiteSpace: "pre-wrap", fontSize: 13, fontFamily: "var(--font)", color: "var(--text-dim)" }}>{docView.body}</pre>
            <div style={{ display: "flex", justifyContent: "flex-end", gap: 8, marginTop: 14 }}>
              <button onClick={() => downloadPdf(`/api/documents/${docView.id}/pdf`, `${docView.title}.pdf`)}>Download PDF</button>
              <button className="ghost" onClick={() => setDocView(null)}>Close</button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
