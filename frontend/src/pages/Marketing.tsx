// Marketing. Campaign structure and AI-generated pieces. External sending is
// a later integration; the pieces export ready for a mail house or dialer.
import { useEffect, useState } from "react";
import { api } from "../api";
import { useSession } from "../store";

export default function Marketing() {
  const { toast } = useSession();
  const [campaigns, setCampaigns] = useState<any[]>([]);
  const [archetypes, setArchetypes] = useState<Record<string, string>>({});
  const [showNew, setShowNew] = useState(false);
  const [name, setName] = useState("");
  const [channel, setChannel] = useState("mail");
  const [selected, setSelected] = useState<any>(null);
  const [gen, setGen] = useState({ archetype: "general", county: "", state: "" });

  const load = () => api.get("/api/campaigns").then(setCampaigns).catch(() => {});
  useEffect(() => {
    load();
    api.get("/api/campaigns/archetypes").then(setArchetypes).catch(() => {});
  }, []);

  async function create(e: React.FormEvent) {
    e.preventDefault();
    try {
      await api.post("/api/campaigns", { name, channel });
      setShowNew(false);
      setName("");
      load();
    } catch (e: any) {
      toast(e.message);
    }
  }

  async function generatePieces() {
    try {
      const pieceTypes = selected.channel === "sms" ? ["sms"] : ["offer_letter", "postcard"];
      const updated = await api.post(`/api/campaigns/${selected.id}/pieces`, {
        archetype: gen.archetype, county: gen.county, state: gen.state, piece_types: pieceTypes,
      });
      setSelected(updated);
      load();
      toast("Pieces generated. Speak to the seller the market surfaced.");
    } catch (e: any) {
      toast(e.message);
    }
  }

  return (
    <div>
      <div className="page-head">
        <div>
          <h1>Campaigns</h1>
          <div className="page-sub">Opportunities enter the system every day, or the system starves. Volume is tracked per channel.</div>
        </div>
        <button className="primary" onClick={() => setShowNew(true)}>New campaign</button>
      </div>

      <div className="grid grid-2">
        <div className="card" style={{ padding: 0 }}>
          <table className="table">
            <thead><tr><th>Name</th><th>Channel</th><th>Status</th><th>Pieces</th></tr></thead>
            <tbody>
              {campaigns.map((c) => (
                <tr key={c.id} onClick={() => setSelected(c)} style={{ background: selected?.id === c.id ? "var(--card-hover)" : undefined }}>
                  <td style={{ fontWeight: 600 }}>{c.name}</td>
                  <td><span className="pill dim">{c.channel}</span></td>
                  <td>{c.status}</td>
                  <td>{(c.pieces || []).length}</td>
                </tr>
              ))}
            </tbody>
          </table>
          {campaigns.length === 0 && <div className="empty">No campaigns yet. Marketing is pillar two for a reason.</div>}
        </div>

        <div className="card">
          {selected ? (
            <>
              <h3 style={{ marginBottom: 12 }}>{selected.name}</h3>
              <div style={{ display: "flex", gap: 8, flexWrap: "wrap", alignItems: "flex-end", marginBottom: 14 }}>
                <div style={{ flex: 1, minWidth: 160 }}>
                  <label>Seller archetype</label>
                  <select value={gen.archetype} onChange={(e) => setGen({ ...gen, archetype: e.target.value })}>
                    {Object.entries(archetypes).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
                  </select>
                </div>
                <div style={{ width: 130 }}>
                  <label>County</label>
                  <input value={gen.county} onChange={(e) => setGen({ ...gen, county: e.target.value })} />
                </div>
                <div style={{ width: 60 }}>
                  <label>ST</label>
                  <input maxLength={2} value={gen.state} onChange={(e) => setGen({ ...gen, state: e.target.value })} />
                </div>
                <button className="primary" onClick={generatePieces}>Generate pieces</button>
              </div>
              {(selected.pieces || []).map((p: any, i: number) => (
                <div key={i} style={{ borderTop: "1px solid var(--border)", padding: "12px 0" }}>
                  <div style={{ display: "flex", gap: 8, marginBottom: 6 }}>
                    <span className="pill">{p.type}</span>
                    <span className="pill dim">{p.archetype}</span>
                    <span style={{ marginLeft: "auto", fontSize: 11.5, color: "var(--text-faint)" }}>
                      merge: {(p.merge_fields || []).join(", ")}
                    </span>
                  </div>
                  <pre style={{ whiteSpace: "pre-wrap", fontSize: 12.5, fontFamily: "var(--font)", color: "var(--text-dim)", margin: 0 }}>
                    {p.body || `${p.front}\n\n${p.back}`}
                  </pre>
                </div>
              ))}
              {(selected.pieces || []).length === 0 && (
                <div className="empty">Pick the archetype the market surfaced and generate the mail that speaks to it.</div>
              )}
            </>
          ) : (
            <div className="empty">Select a campaign to build its pieces.</div>
          )}
        </div>
      </div>

      {showNew && (
        <div className="modal-scrim" onClick={() => setShowNew(false)}>
          <form className="modal" onClick={(e) => e.stopPropagation()} onSubmit={create}>
            <h2 style={{ marginBottom: 16 }}>New campaign</h2>
            <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
              <div><label>Name</label><input value={name} onChange={(e) => setName(e.target.value)} required autoFocus /></div>
              <div>
                <label>Channel</label>
                <select value={channel} onChange={(e) => setChannel(e.target.value)}>
                  <option value="mail">Direct mail</option>
                  <option value="sms">SMS</option>
                  <option value="email">Email</option>
                </select>
              </div>
              <div style={{ display: "flex", gap: 10, justifyContent: "flex-end" }}>
                <button type="button" className="ghost" onClick={() => setShowNew(false)}>Cancel</button>
                <button type="submit" className="primary">Create</button>
              </div>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}
