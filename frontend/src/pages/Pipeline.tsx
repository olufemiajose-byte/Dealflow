// One pipeline, rendered in the role's language. Drag between stages.
// Every card shows the heartbeat: score, owner, probability, next action.
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api";
import { useSession } from "../store";

function scoreColor(score: number) {
  if (score >= 70) return "var(--emerald-strong)";
  if (score >= 40) return "var(--amber)";
  return "var(--red)";
}

export default function Pipeline() {
  const { flags, toast } = useSession();
  const [deals, setDeals] = useState<any[]>([]);
  const [dragOver, setDragOver] = useState<string | null>(null);
  const [showNew, setShowNew] = useState(false);
  const [title, setTitle] = useState("");
  const [value, setValue] = useState("");
  const [source, setSource] = useState("");

  const stages: string[] = flags.pipeline_stages || ["opportunity", "qualification", "offer", "contract", "closing", "closed_won"];
  const labels = flags.stage_labels || {};

  const load = () => {
    api.get("/api/deals").then(setDeals).catch(() => {});
  };
  useEffect(load, []);

  async function moveTo(dealId: string, stage: string) {
    try {
      await api.post(`/api/deals/${dealId}/move`, { stage });
      load();
    } catch (e: any) {
      toast(`Move failed: ${e.message}`);
    }
  }

  async function createDeal(e: React.FormEvent) {
    e.preventDefault();
    try {
      await api.post("/api/deals", {
        title,
        value: value ? Number(value) : null,
        source_channel: source || null,
      });
      setShowNew(false);
      setTitle("");
      setValue("");
      load();
      toast("Opportunity in the system.");
    } catch (e: any) {
      toast(`Failed: ${e.message}`);
    }
  }

  const active = deals.filter((d) => !["closed_lost", "filtered_out"].includes(d.stage));
  const filteredOut = deals.filter((d) => ["closed_lost", "filtered_out"].includes(d.stage));
  const open = active.filter((d) => d.stage !== "closed_won");
  const pipelineValue = open.reduce((a, d) => a + Number(d.value || 0), 0);
  const weightedValue = open.reduce((a, d) => a + Number(d.value || 0) * Number(d.probability || 0), 0);
  const wonValue = active.filter((d) => d.stage === "closed_won").reduce((a, d) => a + Number(d.value || 0), 0);
  const colValue = (col: any[]) => col.reduce((a, d) => a + Number(d.value || 0), 0);

  return (
    <div style={{ maxWidth: "none" }}>
      <div className="page-head">
        <div>
          <h1>Pipeline</h1>
          <div className="page-sub">Every opportunity moves forward or gets filtered out. Nothing sits.</div>
        </div>
        <div style={{ display: "flex", gap: 22, alignItems: "center", flexWrap: "wrap" }}>
          <div>
            <div className="stat-label">Pipeline value</div>
            <div className="stat-value em" style={{ fontSize: 21 }}>${pipelineValue.toLocaleString()}</div>
          </div>
          <div>
            <div className="stat-label">Weighted</div>
            <div className="stat-value" style={{ fontSize: 21 }}>${Math.round(weightedValue).toLocaleString()}</div>
          </div>
          <div>
            <div className="stat-label">Won</div>
            <div className="stat-value" style={{ fontSize: 21 }}>${wonValue.toLocaleString()}</div>
          </div>
          <button className="primary" onClick={() => setShowNew(true)}>New opportunity</button>
        </div>
      </div>

      <div className="kanban">
        {stages.map((stage) => {
          const col = active.filter((d) => d.stage === stage);
          return (
            <div
              key={stage}
              className={`kanban-col${dragOver === stage ? " drag-over" : ""}`}
              onDragOver={(e) => { e.preventDefault(); setDragOver(stage); }}
              onDragLeave={() => setDragOver(null)}
              onDrop={(e) => {
                e.preventDefault();
                setDragOver(null);
                const id = e.dataTransfer.getData("dealId");
                if (id) moveTo(id, stage);
              }}
            >
              <div className="kanban-col-head">
                <span>{(labels as any)[stage] || stage}</span>
                <span style={{ color: "var(--text-faint)", fontWeight: 500 }}>
                  {col.length}{colValue(col) > 0 ? ` · $${colValue(col).toLocaleString()}` : ""}
                </span>
              </div>
              {col.map((d) => {
                const overdue = d.next_action_due && new Date(d.next_action_due) < new Date(new Date().toDateString());
                const missing = !d.next_action || !d.next_action_due;
                return (
                  <div
                    key={d.id}
                    className="deal-card"
                    draggable
                    onDragStart={(e) => e.dataTransfer.setData("dealId", d.id)}
                  >
                    <div className="title">
                      <Link to={`/deals/${d.id}`} style={{ color: "inherit" }}>{d.title}</Link>
                    </div>
                    <div className="deal-meta">
                      <span>
                        <span className="score-dot" style={{ background: scoreColor(d.score) }} />
                        {d.score} · {(Number(d.probability) * 100).toFixed(0)}%
                      </span>
                      <span>{d.value ? `$${Number(d.value).toLocaleString()}` : ""}</span>
                    </div>
                    <div className="deal-meta" style={{ marginTop: 4 }}>
                      <span style={{ overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap", maxWidth: 150 }}>
                        {d.next_action || "No next action"}
                      </span>
                      <span style={{ color: overdue ? "var(--red)" : "var(--text-faint)" }}>
                        {d.next_action_due ? new Date(d.next_action_due).toLocaleDateString(undefined, { month: "short", day: "numeric" }) : ""}
                      </span>
                    </div>
                    {(missing || overdue) && (
                      <div className="deal-defect">{missing ? "Heartbeat defect: set next action" : "Next action overdue"}</div>
                    )}
                  </div>
                );
              })}
              {col.length === 0 && <div className="empty" style={{ padding: "18px 4px" }}>Empty</div>}
            </div>
          );
        })}
        <div className="kanban-col" style={{ opacity: 0.65 }}
          onDragOver={(e) => { e.preventDefault(); setDragOver("filtered_out"); }}
          onDrop={(e) => {
            e.preventDefault();
            setDragOver(null);
            const id = e.dataTransfer.getData("dealId");
            if (id) moveTo(id, "filtered_out");
          }}
        >
          <div className="kanban-col-head">
            <span>{(labels as any)["filtered_out"] || "Filtered Out"} / {(labels as any)["closed_lost"] || "Lost"}</span>
            <span style={{ color: "var(--text-faint)", fontWeight: 500 }}>{filteredOut.length}</span>
          </div>
          {filteredOut.slice(0, 8).map((d) => (
            <div key={d.id} className="deal-card" style={{ opacity: 0.7 }}>
              <div className="title"><Link to={`/deals/${d.id}`} style={{ color: "inherit" }}>{d.title}</Link></div>
            </div>
          ))}
        </div>
      </div>

      {showNew && (
        <div className="modal-scrim" onClick={() => setShowNew(false)}>
          <form className="modal" onClick={(e) => e.stopPropagation()} onSubmit={createDeal}>
            <h2 style={{ marginBottom: 16 }}>New opportunity</h2>
            <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
              <div>
                <label>Title</label>
                <input value={title} onChange={(e) => setTitle(e.target.value)} required maxLength={300} autoFocus />
              </div>
              <div>
                <label>Estimated value ($)</label>
                <input type="number" value={value} onChange={(e) => setValue(e.target.value)} min={0} />
              </div>
              <div>
                <label>Source channel</label>
                <select value={source} onChange={(e) => setSource(e.target.value)}>
                  <option value="">Untracked</option>
                  <option value="direct_mail">Direct mail</option>
                  <option value="sms">SMS</option>
                  <option value="referral">Referral</option>
                  <option value="mls">MLS</option>
                  <option value="broker">Broker</option>
                  <option value="inbound">Inbound</option>
                  <option value="map">Map research</option>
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
