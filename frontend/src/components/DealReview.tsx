import { useState } from "react";
import { api } from "../api";
import { useSession } from "../store";

interface ReviewResult {
  brief: string;
  sources: { label: string; target: string }[];
  mode: "ai" | "record_summary";
}

interface DealReviewProps {
  dealId: string;
  dealTitle: string;
  onSaved: () => void;
}

export default function DealReview({ dealId, dealTitle, onSaved }: DealReviewProps) {
  const { toast } = useSession();
  const [criteria, setCriteria] = useState("");
  const [review, setReview] = useState<ReviewResult | null>(null);
  const [running, setRunning] = useState(false);
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);

  async function runReview() {
    setRunning(true);
    try {
      const result = await api.post("/api/ai/skills/deal-review", { deal_id: dealId, criteria });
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
      const body = criteria.trim()
        ? `${review.brief}\n\nReview criteria supplied\n${criteria.trim()}`
        : review.brief;
      await api.post("/api/ai/execute", {
        action: {
          type: "save_draft",
          payload: {
            deal_id: dealId,
            title: `Deal review: ${dealTitle}`.slice(0, 200),
            doc_type: "deal_review",
            body,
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
      <label htmlFor="deal-review-criteria">Team decision criteria (optional)</label>
      <textarea
        id="deal-review-criteria"
        rows={3}
        maxLength={4000}
        value={criteria}
        placeholder="Paste the requirements your team uses to decide whether to advance this deal."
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
            <button className="small" style={{ marginTop: 10 }} onClick={saveReview} disabled={running || saving || saved}>
              {saved ? "Saved to deal" : saving ? "Saving…" : "Save to deal"}
            </button>
          </div>
        )}
      </div>
    </section>
  );
}
