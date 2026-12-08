import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api";
import { useSession } from "../store";

interface ReviewResult {
  brief: string;
  document_body: string;
  sources: { label: string; target: string; content?: string }[];
  mode: "ai" | "record_summary";
}

interface CriteriaOption {
  id: string;
  preview: string;
  source_ref: string | null;
}

interface DealReviewProps {
  dealId: string;
  dealTitle: string;
  onSaved: () => void;
}

export default function DealReview({ dealId, dealTitle, onSaved }: DealReviewProps) {
  const { toast } = useSession();
  const [criteriaOptions, setCriteriaOptions] = useState<CriteriaOption[] | null>(null);
  const [criteriaLoadFailed, setCriteriaLoadFailed] = useState(false);
  const [criteriaId, setCriteriaId] = useState("");
  const [criteria, setCriteria] = useState("");
  const [review, setReview] = useState<ReviewResult | null>(null);
  const [running, setRunning] = useState(false);
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);

  useEffect(() => {
    let active = true;
    api.get("/api/ai/skills/deal-review/criteria").then((items) => {
      if (active) setCriteriaOptions(items);
    }).catch(() => {
      if (active) setCriteriaLoadFailed(true);
    });
    return () => { active = false; };
  }, []);

  async function runReview() {
    setRunning(true);
    try {
      const result = await api.post("/api/ai/skills/deal-review", {
        deal_id: dealId,
        criteria,
        criteria_id: criteriaId || null,
      });
      setReview(result);
      setSaved(false);
    } catch (error) {
      toast(error instanceof Error ? error.message : "Could not review this deal.");
    } finally {
      setRunning(false);
    }
  }

  async function saveReview() {
    if (!review || saving || saved) return;
    setSaving(true);
    try {
      await api.post("/api/ai/execute", {
        action: {
          type: "save_draft",
          payload: {
            deal_id: dealId,
            title: `Deal review: ${dealTitle}`.slice(0, 200),
            doc_type: "deal_review",
            body: review.document_body,
          },
        },
      });
      setSaved(true);
      toast("Review saved to the deal’s documents.");
      onSaved();
    } catch (error) {
      toast(error instanceof Error ? error.message : "Could not save this review.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <section className="card" style={{ marginBottom: 18 }} aria-labelledby="deal-review-title">
      <h2 id="deal-review-title">Review this deal</h2>
      <p style={{ color: "var(--text-dim)", margin: "6px 0 14px" }}>
        Draft a partner brief from the deal record and recent notes.
      </p>
      {criteriaOptions && criteriaOptions.length > 0 && (
        <>
          <label htmlFor="deal-review-saved-option">Saved team criteria (optional)</label>
          <select
            id="deal-review-saved-option"
            value={criteriaId}
            disabled={running || saving}
            onChange={(event) => {
              setCriteriaId(event.target.value);
              setReview(null);
            }}
          >
            <option value="">No saved criteria</option>
            {criteriaOptions.map((item) => (
              <option key={item.id} value={item.id}>
                {item.source_ref || item.preview.trim().slice(0, 100) || "Untitled criteria"}
              </option>
            ))}
          </select>
        </>
      )}
      <p style={{ margin: "6px 0 12px" }}>
        {criteriaLoadFailed && "Could not load saved criteria. "}
        <Link to="/documents">Manage saved criteria in Documents and Memory</Link>
      </p>
      <label htmlFor="deal-review-criteria">Deal-specific criteria (optional)</label>
      <textarea
        id="deal-review-criteria"
        rows={3}
        maxLength={4000}
        value={criteria}
        placeholder="Add any requirements specific to this deal."
        disabled={running || saving}
        onChange={(event) => {
          setCriteria(event.target.value);
          setReview(null);
        }}
      />
      <button className="primary small" style={{ marginTop: 8 }} onClick={runReview} disabled={running || saving}>
        {running ? "Reviewing…" : "Run deal review"}
      </button>
      <div aria-live="polite">
        {review && (
          <div style={{ marginTop: 16 }}>
            <h3>{review.mode === "ai" ? "Draft decision brief" : "Record summary · AI unavailable"}</h3>
            <p style={{ whiteSpace: "pre-wrap", overflowWrap: "anywhere", marginTop: 8 }}>{review.brief}</p>
            <p style={{ marginTop: 8 }}>
              Review inputs{" "}
              {review.sources.map((source, index) => (
                <span key={source.target}>
                  {index > 0 && " · "}
                  <a href={`#${source.target}`}>{source.label}</a>
                </span>
              ))}
            </p>
            {review.sources.filter((source) => source.content).map((source) => (
              <details key={source.target} style={{ marginTop: 8 }}>
                <summary id={source.target}>{source.label} used</summary>
                <p style={{ whiteSpace: "pre-wrap", overflowWrap: "anywhere", marginTop: 6 }}>{source.content}</p>
              </details>
            ))}
            <button className="small" style={{ marginTop: 10 }} onClick={saveReview} disabled={running || saving || saved}>
              {saved ? "Saved to deal" : saving ? "Saving…" : "Save to deal"}
            </button>
          </div>
        )}
      </div>
    </section>
  );
}
