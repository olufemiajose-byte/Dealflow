// The map. Everything is spatial. Pins colored by stage, detail panel with
// DataTree data and one-click Add to Pipeline, Generate Offer, Add Task.
import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import mapboxgl from "mapbox-gl";
import { api } from "../api";
import { useSession } from "../store";

const STAGE_COLORS: Record<string, string> = {
  opportunity: "#5ca6e5", qualification: "#5ca6e5", analysis: "#f5b04c",
  offer: "#f5b04c", negotiation: "#f5b04c", contract: "#34d399",
  due_diligence: "#34d399", closing: "#10b981", disposition: "#a78bfa",
  closed_won: "#10b981",
};

export default function MapPage() {
  const { config, flags, toast } = useSession();
  const nav = useNavigate();
  const mapDiv = useRef<HTMLDivElement>(null);
  const mapRef = useRef<mapboxgl.Map | null>(null);
  const [records, setRecords] = useState<any[]>([]);
  const [selected, setSelected] = useState<any>(null);
  const [env, setEnv] = useState<any>(null);
  const [search, setSearch] = useState({ apn: "", address: "", county: "", state: "" });
  const [style, setStyle] = useState("satellite-streets-v12");

  useEffect(() => {
    api.get("/api/map/records").then((d) => setRecords(d.records)).catch(() => {});
  }, []);

  useEffect(() => {
    if (!config.mapbox_token || !mapDiv.current || mapRef.current) return;
    mapboxgl.accessToken = config.mapbox_token;
    const map = new mapboxgl.Map({
      container: mapDiv.current,
      style: `mapbox://styles/mapbox/${style}`,
      center: [-82.55, 35.6],
      zoom: 9,
      pitch: 0,
    });
    map.addControl(new mapboxgl.NavigationControl());
    mapRef.current = map;
    return () => { map.remove(); mapRef.current = null; };
  }, [config.mapbox_token]);

  useEffect(() => {
    mapRef.current?.setStyle(`mapbox://styles/mapbox/${style}`);
  }, [style]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;
    const markers: mapboxgl.Marker[] = [];
    records.forEach((r) => {
      if (r.lat == null || r.lng == null) return;
      const el = document.createElement("div");
      el.style.cssText = `width:14px;height:14px;border-radius:99px;border:2px solid #0a0c0b;cursor:pointer;background:${r.deal_stage ? STAGE_COLORS[r.deal_stage] || "#8fa398" : "#8fa398"}`;
      el.onclick = () => select(r);
      markers.push(new mapboxgl.Marker(el).setLngLat([r.lng, r.lat]).addTo(map));
    });
    if (records.length) {
      const first = records.find((r) => r.lat != null);
      if (first) map.flyTo({ center: [first.lng, first.lat], zoom: 10 });
    }
    return () => markers.forEach((m) => m.remove());
  }, [records]);

  async function select(r: any) {
    setEnv(null);
    const detail = await api.get(`/api/property/${r.id}/detail`).catch(() => r);
    setSelected(detail);
    api.get(`/api/property/${r.id}/environmental`).then(setEnv).catch(() => {});
  }

  async function doSearch(e: React.FormEvent) {
    e.preventDefault();
    try {
      const prop = await api.post("/api/property/search", {
        apn: search.apn || null, address: search.address || null,
        county: search.county || null, state: search.state || null,
      });
      const d = await api.get("/api/map/records");
      setRecords(d.records);
      setSelected(prop);
      if (prop.lat && mapRef.current) mapRef.current.flyTo({ center: [prop.lng, prop.lat], zoom: 13 });
      toast("Property pulled and saved.");
    } catch (e: any) {
      toast(e.message);
    }
  }

  async function addToPipeline() {
    try {
      const res = await api.post("/api/ai/execute", {
        action: { type: "add_to_pipeline", payload: { property_id: selected.id } },
      });
      toast("Added to pipeline.");
      nav(`/deals/${res.deal.id}`);
    } catch (e: any) {
      toast(e.message);
    }
  }

  return (
    <div style={{ position: "relative", height: "calc(100vh - 56px)", margin: "-28px -34px" }}>
      {config.mapbox_token ? (
        <div ref={mapDiv} style={{ position: "absolute", inset: 0 }} />
      ) : (
        <div className="empty" style={{ paddingTop: 140 }}>
          Set MAPBOX_TOKEN in the backend environment to light up the map. Property search below still works.
        </div>
      )}

      <form
        onSubmit={doSearch}
        className="card"
        style={{ position: "absolute", top: 16, left: 16, width: 300, zIndex: 5, display: "flex", flexDirection: "column", gap: 8 }}
      >
        <h3>Property lookup</h3>
        <input placeholder="APN" value={search.apn} onChange={(e) => setSearch({ ...search, apn: e.target.value })} />
        <input placeholder="Address" value={search.address} onChange={(e) => setSearch({ ...search, address: e.target.value })} />
        <div style={{ display: "flex", gap: 8 }}>
          <input placeholder="County" value={search.county} onChange={(e) => setSearch({ ...search, county: e.target.value })} />
          <input placeholder="ST" maxLength={2} style={{ width: 64 }} value={search.state} onChange={(e) => setSearch({ ...search, state: e.target.value })} />
        </div>
        <div style={{ display: "flex", gap: 8 }}>
          <button className="primary small" type="submit">Search DataTree</button>
          <select value={style} onChange={(e) => setStyle(e.target.value)} style={{ fontSize: 12 }}>
            <option value="satellite-streets-v12">Satellite</option>
            <option value="dark-v11">Dark</option>
            <option value="outdoors-v12">Terrain</option>
            <option value="streets-v12">Streets</option>
          </select>
        </div>
      </form>

      {selected && (
        <div className="card" style={{ position: "absolute", top: 16, right: 16, width: 340, zIndex: 5, maxHeight: "80%", overflowY: "auto" }}>
          <div style={{ display: "flex", justifyContent: "space-between" }}>
            <h3>{selected.address || `${selected.county} parcel`}</h3>
            <button className="ghost small" onClick={() => setSelected(null)}>Close</button>
          </div>
          <div style={{ fontSize: 13, display: "grid", gridTemplateColumns: "auto 1fr", gap: "4px 12px", marginTop: 10 }}>
            <span style={{ color: "var(--text-dim)" }}>APN</span><span>{selected.apn}</span>
            <span style={{ color: "var(--text-dim)" }}>County</span><span>{selected.county}, {selected.state}</span>
            <span style={{ color: "var(--text-dim)" }}>Acreage</span><span>{selected.acreage ?? "n/a"}</span>
            <span style={{ color: "var(--text-dim)" }}>Owner</span><span>{selected.owner_name || "n/a"}</span>
            <span style={{ color: "var(--text-dim)" }}>Mailing</span><span>{selected.owner_mailing_address || "n/a"}</span>
            <span style={{ color: "var(--text-dim)" }}>Assessed</span><span>{selected.assessed_value ? `$${Number(selected.assessed_value).toLocaleString()}` : "n/a"}</span>
            <span style={{ color: "var(--text-dim)" }}>Last sale</span><span>{selected.last_sale_price ? `$${Number(selected.last_sale_price).toLocaleString()} (${selected.last_sale_date || "?"})` : "n/a"}</span>
          </div>
          {env && (
            <div style={{ marginTop: 12, fontSize: 13 }}>
              <div className="stat-label">Environmental</div>
              <div style={{ display: "flex", gap: 6, flexWrap: "wrap", marginTop: 6 }}>
                <span className={`pill ${["A", "AE", "VE"].includes(env.flood_zone) ? "red" : ""}`}>Flood {env.flood_zone}</span>
                <span className={`pill ${env.wetlands ? "amber" : "dim"}`}>{env.wetlands ? "Wetlands flagged" : "No wetlands flag"}</span>
                <span className={`pill ${env.slope_flag === "steep" ? "amber" : "dim"}`}>Slope: {env.slope_flag}</span>
              </div>
            </div>
          )}
          <div style={{ display: "flex", gap: 8, marginTop: 14, flexWrap: "wrap" }}>
            {selected.deals?.length ? (
              <button className="small" onClick={() => nav(`/deals/${selected.deals[0].id}`)}>Open deal</button>
            ) : (
              <button className="primary small" onClick={addToPipeline}>Add to pipeline</button>
            )}
            <button className="small" onClick={() => api.post(`/api/property/${selected.id}/refresh`).then(setSelected)}>Refresh data</button>
          </div>
        </div>
      )}
    </div>
  );
}
