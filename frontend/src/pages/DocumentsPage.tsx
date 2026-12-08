// Templates and the knowledge layer. Uploaded templates feed the AI's memory.
import { useEffect, useState } from "react";
import { api } from "../api";
import { useSession } from "../store";

export default function DocumentsPage() {
  const { toast, user } = useSession();
  const [templates, setTemplates] = useState<any[]>([]);
  const [knowledge, setKnowledge] = useState<any[]>([]);
  const [view, setView] = useState<any>(null);
  const [showUpload, setShowUpload] = useState(false);
  const [upload, setUpload] = useState({ title: "", doc_type: "contract", body_template: "" });
  const [kUpload, setKUpload] = useState({ kind: "sop", content: "", name: "" });
  const [showK, setShowK] = useState(false);

  const load = () => {
    api.get("/api/templates").then(setTemplates).catch(() => {});
    api.get("/api/knowledge").then(setKnowledge).catch(() => {});
  };
  useEffect(load, []);

  async function doUpload(e: React.FormEvent) {
    e.preventDefault();
    try {
      await api.post("/api/templates", upload);
      setShowUpload(false);
      setUpload({ title: "", doc_type: "contract", body_template: "" });
      load();
      toast("Template saved. It also feeds your AI's memory.");
    } catch (e: any) {
      toast(e.message);
    }
  }

  async function doKnowledge(e: React.FormEvent) {
    e.preventDefault();
    try {
      await api.post("/api/knowledge", {
        kind: kUpload.kind,
        content: kUpload.content,
        source_ref: kUpload.kind === "criteria" ? kUpload.name.trim() || null : null,
      });
      setShowK(false);
      setKUpload({ kind: "sop", content: "", name: "" });
      load();
      toast("Added to your knowledge layer. Your AI now knows it.");
    } catch (e: any) {
      toast(e.message);
    }
  }

  return (
    <div>
      <div className="page-head">
        <div>
          <h1>Documents and Memory</h1>
          <div className="page-sub">Contracts live in the pillars where they are used. Everything uploaded compounds your AI's knowledge of the business.</div>
        </div>
        <div style={{ display: "flex", gap: 8 }}>
          <button onClick={() => setShowK(true)}>Add knowledge</button>
          <button className="primary" onClick={() => setShowUpload(true)}>Upload template</button>
        </div>
      </div>

      <div className="grid grid-2">
        <div className="card" style={{ padding: 0 }}>
          <table className="table">
            <thead><tr><th>Template</th><th>Role</th><th>Type</th><th>Source</th></tr></thead>
            <tbody>
              {templates.map((t) => (
                <tr key={t.id} onClick={() => api.get(`/api/templates/${t.id}`).then(setView)}>
                  <td style={{ fontWeight: 600 }}>{t.title}</td>
                  <td style={{ color: "var(--text-dim)" }}>{t.role_key}</td>
                  <td><span className="pill dim">{t.doc_type}</span></td>
                  <td>{t.org_id ? <span className="pill">yours</span> : <span className="pill dim">seeded</span>}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <div className="card">
          <h3 style={{ marginBottom: 10 }}>Knowledge layer</h3>
          <p style={{ fontSize: 12.5, color: "var(--text-dim)", marginBottom: 10 }}>
            Transcripts, SOPs, criteria, closed-deal lessons, corrections. The longer this account lives, the more your AI knows the business.
          </p>
          {knowledge.map((k) => (
            <div key={k.id} style={{ padding: "8px 0", borderBottom: "1px solid var(--border)", fontSize: 13 }}>
              <span className="pill dim" style={{ marginRight: 8 }}>{k.kind}</span>
              {k.kind === "criteria" && k.source_ref && <strong style={{ marginRight: 8 }}>{k.source_ref}</strong>}
              <span style={{ color: "var(--text-dim)" }}>{k.preview.slice(0, 110)}…</span>
            </div>
          ))}
          {knowledge.length === 0 && <div className="empty">Empty memory. Upload an SOP or close a deal.</div>}
        </div>
      </div>

      {view && (
        <div className="modal-scrim" onClick={() => setView(null)}>
          <div className="modal" onClick={(e) => e.stopPropagation()}>
            <h2 style={{ marginBottom: 12 }}>{view.title}</h2>
            <pre style={{ whiteSpace: "pre-wrap", fontSize: 12.5, fontFamily: "var(--font)", color: "var(--text-dim)" }}>{view.body_template}</pre>
            <div style={{ textAlign: "right" }}><button className="ghost" onClick={() => setView(null)}>Close</button></div>
          </div>
        </div>
      )}

      {showUpload && (
        <div className="modal-scrim" onClick={() => setShowUpload(false)}>
          <form className="modal" onClick={(e) => e.stopPropagation()} onSubmit={doUpload}>
            <h2 style={{ marginBottom: 14 }}>Upload template</h2>
            <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
              <div><label>Title</label><input value={upload.title} onChange={(e) => setUpload({ ...upload, title: e.target.value })} required /></div>
              <div><label>Type key</label><input value={upload.doc_type} onChange={(e) => setUpload({ ...upload, doc_type: e.target.value })} /></div>
              <div>
                <label>Body. Merge fields like {"{{contact.first_name}}"}, {"{{property.address}}"}, {"{{deal.value}}"}, {"{{today}}"}</label>
                <textarea rows={10} value={upload.body_template} onChange={(e) => setUpload({ ...upload, body_template: e.target.value })} required />
              </div>
              <div style={{ display: "flex", gap: 10, justifyContent: "flex-end" }}>
                <button type="button" className="ghost" onClick={() => setShowUpload(false)}>Cancel</button>
                <button className="primary" type="submit">Save</button>
              </div>
            </div>
          </form>
        </div>
      )}

      {showK && (
        <div className="modal-scrim" onClick={() => setShowK(false)}>
          <form className="modal" onClick={(e) => e.stopPropagation()} onSubmit={doKnowledge}>
            <h2 style={{ marginBottom: 14 }}>Add to knowledge</h2>
            <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
              <div>
                <label>Kind</label>
                <select value={kUpload.kind} onChange={(e) => setKUpload({ ...kUpload, kind: e.target.value })}>
                  <option value="sop">SOP</option>
                  <option value="criteria">Criteria</option>
                  <option value="document">Document</option>
                </select>
              </div>
              {kUpload.kind === "criteria" && (
                <div>
                  <label htmlFor="knowledge-criteria-name">Criteria name (optional)</label>
                  <input
                    id="knowledge-criteria-name"
                    value={kUpload.name}
                    maxLength={300}
                    onChange={(e) => setKUpload({ ...kUpload, name: e.target.value })}
                  />
                </div>
              )}
              <div>
                <label htmlFor="knowledge-content">Content</label>
                <textarea
                  id="knowledge-content"
                  aria-describedby={kUpload.kind === "criteria" ? "knowledge-criteria-help" : undefined}
                  rows={10}
                  value={kUpload.content}
                  onChange={(e) => setKUpload({ ...kUpload, content: e.target.value })}
                  required
                />
                {kUpload.kind === "criteria" && (
                  <p id="knowledge-criteria-help">Deal reviews can use checklists up to 12,000 characters.</p>
                )}
              </div>
              <div style={{ display: "flex", gap: 10, justifyContent: "flex-end" }}>
                <button type="button" className="ghost" onClick={() => setShowK(false)}>Cancel</button>
                <button className="primary" type="submit">Save</button>
              </div>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}
