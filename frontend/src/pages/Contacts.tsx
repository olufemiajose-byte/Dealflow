// Contacts. For a broker this is the portfolio; for a wholesaler the buyer
// list; for everyone, relationships are pipeline.
import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { api } from "../api";
import { useSession } from "../store";

const TYPES = ["seller", "buyer", "owner", "tenant", "client", "broker", "lender", "vendor"];

export default function Contacts() {
  const { toast } = useSession();
  const [params, setParams] = useSearchParams();
  const typeFilter = params.get("type") || "";
  const [contacts, setContacts] = useState<any[]>([]);
  const [showNew, setShowNew] = useState(false);
  const [form, setForm] = useState<any>({ first_name: "", last_name: "", phone: "", email: "", contact_type: typeFilter || "seller" });

  const load = () => {
    api.get(`/api/contacts${typeFilter ? `?contact_type=${typeFilter}` : ""}`).then(setContacts).catch(() => {});
  };
  useEffect(load, [typeFilter]);

  async function create(e: React.FormEvent) {
    e.preventDefault();
    try {
      await api.post("/api/contacts", form);
      setShowNew(false);
      setForm({ first_name: "", last_name: "", phone: "", email: "", contact_type: typeFilter || "seller" });
      load();
    } catch (e: any) {
      toast(e.message);
    }
  }

  async function touch(c: any) {
    try {
      await api.post("/api/ai/execute", {
        action: { type: "log_contact_touch", payload: { contact_id: c.id, channel: "call", summary: `Touched base with ${c.first_name}` } },
      });
      toast("Touch logged.");
      load();
    } catch (e: any) {
      toast(e.message);
    }
  }

  return (
    <div>
      <div className="page-head">
        <div>
          <h1>Contacts</h1>
          <div className="page-sub">Every relationship carries a last-touch date. Gaps surface in your briefing.</div>
        </div>
        <div style={{ display: "flex", gap: 8 }}>
          <label className="small" style={{ display: "inline-flex", alignItems: "center", cursor: "pointer", border: "1px solid var(--border-strong)", borderRadius: 8, padding: "6px 14px", fontWeight: 600, fontSize: 13.5, background: "var(--card)", margin: 0, color: "var(--text)" }}>
            Import list (CSV)
            <input
              type="file" accept=".csv,text/csv" style={{ display: "none" }}
              onChange={async (e) => {
                const file = e.target.files?.[0];
                if (!file) return;
                const fd = new FormData();
                fd.append("file", file);
                fd.append("contact_type", typeFilter || "seller");
                try {
                  const res = await fetch("/api/contacts/import", {
                    method: "POST",
                    headers: { Authorization: `Bearer ${localStorage.getItem("df_token")}` },
                    body: fd,
                  });
                  const data = await res.json();
                  if (!res.ok) throw new Error(data.detail || "Import failed");
                  toast(`Imported ${data.created} contacts, ${data.skipped} skipped. Queue them in the dialer.`);
                  load();
                } catch (err: any) {
                  toast(err.message);
                }
                e.target.value = "";
              }}
            />
          </label>
          <button className="primary" onClick={() => setShowNew(true)}>New contact</button>
        </div>
      </div>

      <div style={{ display: "flex", gap: 8, marginBottom: 16, flexWrap: "wrap" }}>
        <button className={typeFilter === "" ? "primary small" : "small"} onClick={() => setParams({})}>All</button>
        {TYPES.map((t) => (
          <button key={t} className={typeFilter === t ? "primary small" : "small"} onClick={() => setParams({ type: t })}>
            {t}s
          </button>
        ))}
      </div>

      <div className="card" style={{ padding: 0 }}>
        <table className="table">
          <thead>
            <tr><th>Name</th><th>Type</th><th>Phone</th><th>Email</th><th>Last contacted</th><th></th></tr>
          </thead>
          <tbody>
            {contacts.map((c) => {
              const days = c.last_contacted_at
                ? Math.floor((Date.now() - new Date(c.last_contacted_at).getTime()) / 86400000)
                : null;
              return (
                <tr key={c.id}>
                  <td style={{ fontWeight: 600 }}>{c.first_name} {c.last_name}</td>
                  <td><span className="pill dim">{c.contact_type}</span></td>
                  <td>{c.phone || ""}</td>
                  <td>{c.email || ""}</td>
                  <td style={{ color: days === null || days > 30 ? "var(--amber)" : "var(--text-dim)" }}>
                    {days === null ? "Never" : days === 0 ? "Today" : `${days} days ago`}
                  </td>
                  <td><button className="ghost small" onClick={() => touch(c)}>Log touch</button></td>
                </tr>
              );
            })}
          </tbody>
        </table>
        {contacts.length === 0 && <div className="empty">No contacts here yet.</div>}
      </div>

      {showNew && (
        <div className="modal-scrim" onClick={() => setShowNew(false)}>
          <form className="modal" onClick={(e) => e.stopPropagation()} onSubmit={create}>
            <h2 style={{ marginBottom: 16 }}>New contact</h2>
            <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 12 }}>
              <div><label>First name</label><input value={form.first_name} onChange={(e) => setForm({ ...form, first_name: e.target.value })} required /></div>
              <div><label>Last name</label><input value={form.last_name} onChange={(e) => setForm({ ...form, last_name: e.target.value })} /></div>
              <div><label>Phone</label><input value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })} /></div>
              <div><label>Email</label><input value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} /></div>
              <div style={{ gridColumn: "1 / -1" }}>
                <label>Type</label>
                <select value={form.contact_type} onChange={(e) => setForm({ ...form, contact_type: e.target.value })}>
                  {TYPES.map((t) => <option key={t} value={t}>{t}</option>)}
                </select>
              </div>
            </div>
            <div style={{ display: "flex", gap: 10, justifyContent: "flex-end", marginTop: 16 }}>
              <button type="button" className="ghost" onClick={() => setShowNew(false)}>Cancel</button>
              <button type="submit" className="primary">Create</button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}
