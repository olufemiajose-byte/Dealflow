import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../api";
import { useSession } from "../store";

export default function Academy() {
  const { toast } = useSession();
  const navigate = useNavigate();
  const [data, setData] = useState<any>(null);
  const [result, setResult] = useState<any>(null);

  const load = () => api.get("/api/academy/playbooks").then(setData).catch((e) => toast(e.message));
  useEffect(() => { load(); }, []);

  async function run(id: string) {
    try {
      const res = await api.post(`/api/academy/playbooks/${id}/run`);
      setResult(res);
      toast(res.status === "blocked" ? "Playbook blocked on missing connections." : "Playbook ran on this business.");
      load();
      const threadId = res.thread?.id;
      if (threadId) navigate(`/intelligence?thread=${threadId}`);
    } catch (e: any) {
      toast(e.message);
    }
  }

  if (!data) return <div className="empty">Loading Academy.</div>;

  return (
    <div>
      <div className="page-head">
        <div>
          <h1>Academy</h1>
          <div className="page-sub">Strategy playbooks with prerequisites, permissions, and a Run on my business action.</div>
        </div>
      </div>
      <div className="platform-stack">
        {(data.playbooks || []).map((p: any) => (
          <div key={p.id} className="platform-row">
            <div>
              <strong>{p.title}</strong>
              <p>{p.summary}</p>
              <p className="page-sub">Prerequisites: {(p.prerequisites || []).join("; ")}</p>
              <p className="page-sub">Measurement: {p.measurement}</p>
              {(data.runs || []).filter((r: any) => r.playbook_id === p.id).slice(0, 1).map((r: any) => (
                <p key={r.id} className="page-sub">Latest status: {r.status}</p>
              ))}
            </div>
            <button className="primary small" onClick={() => run(p.id)}>Run on my business</button>
          </div>
        ))}
      </div>
      {result && (
        <div className="platform-detail">
          <h3>Latest run</h3>
          <p>{result.finding || result.investigation?.finding}</p>
          {result.status === "blocked" && <p className="page-sub">Missing: {(result.missing || []).join(", ")}</p>}
        </div>
      )}
    </div>
  );
}
