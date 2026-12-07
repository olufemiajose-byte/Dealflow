// The map: Crexi's list-and-map research pattern merged with PropStream's
// parcel detail and filters, on MapLibre GL with free tile services.
// No API key, no token: Esri World Imagery for satellite, OpenStreetMap for
// streets, Carto for dark. The layer set adapts to the role: land runs the
// market hot spot heat layer; every role gets its own filter language.
import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import * as maplibregl from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";
import { api } from "../api";
import { useSession } from "../store";
import { EnvironmentalPanel, PropertyOverviewPanel } from "../components/PropertyPanels";

const STAGE_COLORS: Record<string, string> = {
  opportunity: "#5ca6e5", qualification: "#5ca6e5", analysis: "#f5b04c",
  offer: "#f5b04c", negotiation: "#f5b04c", contract: "#34d399",
  due_diligence: "#34d399", closing: "#10b981", disposition: "#a78bfa",
  closed_won: "#10b981",
};

function rasterStyle(name: string, tiles: string[], attribution: string): any {
  return {
    version: 8,
    sources: { base: { type: "raster", tiles, tileSize: 256, attribution } },
    layers: [{ id: "base", type: "raster", source: "base" }],
  };
}

// Tiles load through the backend proxy: one place to swap providers,
// server-side caching, no CORS, and generated fallback tiles if the
// upstream is unreachable, so the map never renders blank.
const BASEMAPS: Record<string, { label: string; style: any }> = {
  satellite: { label: "Satellite", style: rasterStyle("satellite", ["/api/tiles/satellite/{z}/{x}/{y}.png"], "Esri, Maxar, Earthstar Geographics") },
  streets: { label: "Streets", style: rasterStyle("streets", ["/api/tiles/streets/{z}/{x}/{y}.png"], "© OpenStreetMap contributors") },
  dark: { label: "Dark", style: rasterStyle("dark", ["/api/tiles/dark/{z}/{x}/{y}.png"], "© OpenStreetMap contributors © CARTO") },
  terrain: { label: "Terrain", style: rasterStyle("terrain", ["/api/tiles/terrain/{z}/{x}/{y}.png"], "Esri, USGS") },
};

// Role-specific filter vocabulary. Same map engine, different lens.
function roleFilters(roleKey: string | undefined) {
  switch (roleKey) {
    case "land_investor":
      return { hotspots: true, sizeLabel: "Acreage", statusLabel: "Deal stage", niche: "Vacant land research: hot spots show where sold volume concentrates." };
    case "multifamily_investor":
      return { hotspots: true, sizeLabel: "Units", statusLabel: "Deal stage", niche: "Submarket research: hot spots show transaction velocity." };
    case "wholesaler":
    case "residential_flipper":
      return { hotspots: true, sizeLabel: "Value", statusLabel: "Deal stage", niche: "Distress research: hot spots show flip and assignment activity." };
    case "broker_agent":
      return { hotspots: true, sizeLabel: "Price", statusLabel: "Status", niche: "Farm area view: listings, buyer targets, and where sales run hot." };
    case "section8_rental":
      return { hotspots: true, sizeLabel: "Doors", statusLabel: "Status", niche: "Rental research: hot spots show rent-to-price activity." };
    case "property_manager":
      return { hotspots: false, sizeLabel: "Doors", statusLabel: "Status", niche: "Your doors under management and owner targets, spatially." };
    case "str_operator":
      return { hotspots: true, sizeLabel: "Units", statusLabel: "Status", niche: "STR research: hot spots show booking demand concentration." };
    case "developer":
      return { hotspots: true, sizeLabel: "Acreage", statusLabel: "Status", niche: "Site research: hot spots show absorption and entitlement activity." };
    case "private_lender":
      return { hotspots: false, sizeLabel: "Loan", statusLabel: "Status", niche: "Your collateral on the map: every active loan, spatially." };
    default:
      return { hotspots: true, sizeLabel: "Size", statusLabel: "Status", niche: "Your properties, deals, and targets, spatially." };
  }
}

export default function MapPage() {
  const { flags, profile, toast } = useSession();
  const nav = useNavigate();
  const mapDiv = useRef<HTMLDivElement>(null);
  const mapRef = useRef<maplibregl.Map | null>(null);
  const markersRef = useRef<maplibregl.Marker[]>([]);
  const [records, setRecords] = useState<any[]>([]);
  const [hotspots, setHotspots] = useState<any[]>([]);
  const [hotspotMeta, setHotspotMeta] = useState<{ source?: string; notes?: string; next_step?: string }>({});
  const [selected, setSelected] = useState<any>(null);
  const [tab, setTab] = useState<"overview" | "comps" | "environmental">("overview");
  const [comps, setComps] = useState<any[]>([]);
  const [env, setEnv] = useState<any>(null);
  const [basemap, setBasemap] = useState("satellite");
  const [showHeat, setShowHeat] = useState(true);
  const [showList, setShowList] = useState(true);
  const [dealsOnly, setDealsOnly] = useState(false);
  const [minSize, setMinSize] = useState("");
  const [search, setSearch] = useState({ apn: "", address: "", county: "", state: "" });
  const [searchError, setSearchError] = useState<string | null>(null);
  const [showSearch, setShowSearch] = useState(false);

  const rf = roleFilters(profile?.role_key);

  const load = () => {
    api.get("/api/map/records").then((d) => setRecords(d.records)).catch(() => {});
    api.get("/api/map/hotspots")
      .then((d) => {
        setHotspots(d.points || []);
        setHotspotMeta({ source: d.source, notes: d.notes, next_step: d.next_step });
      })
      .catch(() => {
        setHotspots([]);
        setHotspotMeta({ source: "unavailable" });
      });
  };
  useEffect(load, []);

  // Map boot
  useEffect(() => {
    if (!mapDiv.current || mapRef.current) return;
    const map = new maplibregl.Map({
      container: mapDiv.current,
      style: BASEMAPS[basemap].style,
      center: [-82.55, 35.6],
      zoom: 9,
      attributionControl: { compact: true } as any,
    });
    map.addControl(new maplibregl.NavigationControl({ showCompass: false }), "bottom-right");
    mapRef.current = map;
    return () => { map.remove(); mapRef.current = null; };
  }, []);

  // Basemap switch (re-add data layers after style loads)
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;
    map.setStyle(BASEMAPS[basemap].style);
    map.once("styledata", () => addHeatLayer(map));
  }, [basemap]);

  function addHeatLayer(map: maplibregl.Map) {
    if (!rf.hotspots || !hotspots.length) return;
    const data = {
      type: "FeatureCollection",
      features: hotspots.map((p) => ({
        type: "Feature",
        geometry: { type: "Point", coordinates: [p.lng, p.lat] },
        properties: { weight: p.weight },
      })),
    };
    const add = () => {
      if (map.getSource("hot")) {
        (map.getSource("hot") as any).setData(data);
      } else {
        map.addSource("hot", { type: "geojson", data: data as any });
        map.addLayer({
          id: "hotspots",
          type: "heatmap",
          source: "hot",
          paint: {
            "heatmap-weight": ["get", "weight"],
            "heatmap-intensity": 1.1,
            "heatmap-radius": 42,
            "heatmap-opacity": 0.55,
            "heatmap-color": [
              "interpolate", ["linear"], ["heatmap-density"],
              0, "rgba(0,0,0,0)",
              0.25, "rgba(52,211,153,0.25)",
              0.5, "rgba(245,176,76,0.45)",
              0.8, "rgba(229,97,92,0.65)",
              1, "rgba(229,60,60,0.85)",
            ],
          },
        });
      }
      map.setLayoutProperty("hotspots", "visibility", showHeat ? "visible" : "none");
    };
    if (map.isStyleLoaded()) add();
    else map.once("load", add);
  }

  useEffect(() => {
    const map = mapRef.current;
    if (map) addHeatLayer(map);
  }, [hotspots]);

  useEffect(() => {
    const map = mapRef.current;
    if (map && map.getLayer("hotspots")) {
      map.setLayoutProperty("hotspots", "visibility", showHeat ? "visible" : "none");
    }
  }, [showHeat]);

  const filtered = records.filter((r) => {
    if (dealsOnly && !r.deal_id) return false;
    if (minSize && (r.acreage ?? 0) < Number(minSize)) return false;
    return true;
  });

  // Markers
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;
    markersRef.current.forEach((m) => m.remove());
    markersRef.current = [];
    filtered.forEach((r) => {
      if (r.lat == null || r.lng == null) return;
      const el = document.createElement("div");
      const color = r.deal_stage ? STAGE_COLORS[r.deal_stage] || "#8fa398" : "#aab7c0";
      el.style.cssText = `width:15px;height:15px;border-radius:99px;border:2.5px solid #fff;box-shadow:0 1px 4px rgba(0,0,0,.5);cursor:pointer;background:${color}`;
      el.onclick = () => select(r);
      markersRef.current.push(new maplibregl.Marker({ element: el }).setLngLat([r.lng, r.lat]).addTo(map));
    });
    if (filtered.length && !selected) {
      const first = filtered.find((r) => r.lat != null);
      if (first) map.flyTo({ center: [first.lng, first.lat], zoom: 9.5 });
    }
  }, [records, dealsOnly, minSize]);

  async function select(r: any) {
    setTab("overview");
    setComps([]);
    setEnv(null);
    const detail = await api.get(`/api/property/${r.id}/detail`).catch(() => r);
    setSelected(detail);
    mapRef.current?.flyTo({ center: [r.lng, r.lat], zoom: 13.5 });
    api.get(`/api/property/${r.id}/comps`).then((d) => setComps(d.comps)).catch(() => {});
    api.get(`/api/property/${r.id}/environmental`)
      .then(setEnv)
      .catch(() =>
        setEnv({
          source: "unavailable",
          flood_zone: null,
          wetlands: null,
          slope_flag: null,
          utilities: {},
          notes: "Live environmental data is unavailable.",
          next_step: "Verify FEMA flood panel, USFWS NWI wetlands overlay, topography and slope, and utility availability with county Environmental Health.",
        })
      );
  }

  async function refreshSelected() {
    if (!selected?.id) return;
    try {
      const updated = await api.post(`/api/property/${selected.id}/refresh`);
      setSelected(updated);
      load();
      api.get(`/api/property/${selected.id}/environmental`).then(setEnv).catch(() => {});
      toast(
        updated.data_source === "live"
          ? "Property refreshed from live DataTree."
          : "Demo property fixture refreshed (not live DataTree data)."
      );
    } catch (err: any) {
      toast(err.message);
    }
  }

  async function doSearch(e: React.FormEvent) {
    e.preventDefault();
    setSearchError(null);
    try {
      const p = await api.post("/api/property/search", {
        apn: search.apn || null, address: search.address || null,
        county: search.county || null, state: search.state || null,
      });
      setShowSearch(false);
      load();
      select(p);
      toast(
        p.data_source === "live"
          ? "Property pulled from live DataTree and saved."
          : "Demo property fixture loaded (not live DataTree data)."
      );
    } catch (err: any) {
      setSearchError(err.message);
      toast(err.message);
    }
  }

  async function addToPipeline() {
    try {
      const res = await api.post("/api/ai/execute", {
        action: { type: "add_to_pipeline", payload: { property_id: selected.id } },
      });
      toast("Added to pipeline with the heartbeat set.");
      nav(`/deals/${res.deal.id}`);
    } catch (e: any) {
      toast(e.message);
    }
  }

  return (
    <div style={{ position: "relative", height: "calc(100vh - 56px)", margin: "-28px -34px", display: "flex", flexDirection: "column" }}>
      {/* Filter toolbar, Crexi register */}
      <div style={{ display: "flex", gap: 10, alignItems: "center", padding: "10px 16px", background: "var(--card)", borderBottom: "1px solid var(--border)", flexWrap: "wrap", zIndex: 6 }}>
        <b style={{ fontSize: 14 }}>Map</b>
        <span style={{ color: "var(--text-faint)", fontSize: 12 }}>{rf.niche}</span>
        <span style={{ flex: 1 }} />
        <div className="segmented">
          {Object.entries(BASEMAPS).map(([k, v]) => (
            <button key={k} className={basemap === k ? "on" : ""} onClick={() => setBasemap(k)}>{v.label}</button>
          ))}
        </div>
        <input
          placeholder={`Min ${rf.sizeLabel.toLowerCase()}`} value={minSize}
          onChange={(e) => setMinSize(e.target.value)}
          style={{ width: 110, padding: "6px 10px", fontSize: 12.5 }}
        />
        <button className={dealsOnly ? "primary small" : "small"} onClick={() => setDealsOnly(!dealsOnly)}>In pipeline</button>
        {rf.hotspots && (
          hotspotMeta.source === "unavailable" ? (
            <button
              className="small"
              disabled
              title={[hotspotMeta.notes, hotspotMeta.next_step].filter(Boolean).join(" ")}
            >
              Hot spots unavailable
            </button>
          ) : (
            <button className={showHeat ? "primary small" : "small"} onClick={() => setShowHeat(!showHeat)}>
              {hotspotMeta.source === "demo" ? "Hot spots (demo)" : "Hot spots"}
            </button>
          )
        )}
        <button className="small" onClick={() => setShowList(!showList)}>{showList ? "Hide list" : "Show list"}</button>
        <button className="primary small" onClick={() => { setSearchError(null); setShowSearch(true); }}>Property lookup</button>
      </div>

      <div style={{ flex: 1, position: "relative", display: "flex" }}>
        {/* Results list, synced with the map */}
        {showList && (
          <div style={{ width: 290, minWidth: 290, background: "var(--card)", borderRight: "1px solid var(--border)", overflowY: "auto", zIndex: 5 }}>
            <div style={{ padding: "10px 14px", fontSize: 12, color: "var(--text-dim)", borderBottom: "1px solid var(--border)" }}>
              {filtered.length} propert{filtered.length === 1 ? "y" : "ies"}
            </div>
            {filtered.map((r) => (
              <div
                key={r.id + (r.deal_id || "")}
                onClick={() => select(r)}
                style={{
                  padding: "11px 14px", borderBottom: "1px solid var(--border)", cursor: "pointer",
                  background: selected?.id === r.id ? "var(--emerald-dim)" : undefined,
                }}
              >
                <div style={{ fontWeight: 600, fontSize: 13 }}>
                  {r.address || `${r.county} parcel`}
                  {r.data_source === "demo" && <span className="pill amber" style={{ marginLeft: 6 }}>Demo</span>}
                  {r.data_source === "unverified" && <span className="pill dim" style={{ marginLeft: 6 }}>Unverified</span>}
                </div>
                <div style={{ fontSize: 12, color: "var(--text-dim)", marginTop: 2 }}>
                  {r.county}, {r.state} · {r.acreage ?? "?"} ac
                  {r.assessed_value ? ` · $${Number(r.assessed_value).toLocaleString()}` : ""}
                </div>
                {r.deal_stage && (
                  <span className="pill" style={{ marginTop: 5, background: (STAGE_COLORS[r.deal_stage] || "#888") + "22", color: STAGE_COLORS[r.deal_stage] }}>
                    {(flags.stage_labels as any)?.[r.deal_stage] || r.deal_stage}
                  </span>
                )}
              </div>
            ))}
            {filtered.length === 0 && <div className="empty">Nothing matches these filters.</div>}
          </div>
        )}

        <div ref={mapDiv} style={{ flex: 1 }} />

        {/* Parcel detail, PropStream register */}
        {selected && (
          <div className="card" style={{ position: "absolute", top: 14, right: 14, width: 350, zIndex: 5, maxHeight: "88%", overflowY: "auto", padding: 0 }}>
            <div style={{ padding: "14px 16px 10px", borderBottom: "1px solid var(--border)" }}>
              <div style={{ display: "flex", justifyContent: "space-between" }}>
                <h3>{selected.address || `${selected.county} parcel`}</h3>
                <button className="ghost small" onClick={() => setSelected(null)}>Close</button>
              </div>
              <div style={{ fontSize: 12, color: "var(--text-dim)" }}>{selected.county} County, {selected.state} · APN {selected.apn}</div>
              <div className="segmented" style={{ marginTop: 10 }}>
                {(["overview", "comps", "environmental"] as const).map((t) => (
                  <button key={t} className={tab === t ? "on" : ""} onClick={() => setTab(t)}>{t[0].toUpperCase() + t.slice(1)}</button>
                ))}
              </div>
            </div>
            <div style={{ padding: "12px 16px" }}>
              {tab === "overview" && (
                <PropertyOverviewPanel property={selected} />
              )}
              {tab === "comps" && (
                comps.length ? comps.map((c, i) => (
                  <div key={i} style={{ display: "flex", justifyContent: "space-between", padding: "7px 0", borderBottom: "1px solid var(--border)", fontSize: 12.5 }}>
                    <span>
                      <span className={`pill ${c.status === "sold" ? "" : "blue"}`} style={{ marginRight: 6 }}>{c.status === "sold" ? "Sold" : "Listed"}</span>
                      {c.acreage} ac · {c.distance_miles} mi
                    </span>
                    <span style={{ fontWeight: 600 }}>${Number(c.price_per_acre).toLocaleString()}/ac</span>
                  </div>
                )) : <div className="empty">Loading comps.</div>
              )}
              {tab === "environmental" && (
                <EnvironmentalPanel env={env} />
              )}
              <div style={{ display: "flex", gap: 8, marginTop: 14, flexWrap: "wrap" }}>
                {selected.deals?.length ? (
                  <button className="small" onClick={() => nav(`/deals/${selected.deals[0].id}`)}>Open deal</button>
                ) : (
                  <button className="primary small" onClick={addToPipeline}>Add to pipeline</button>
                )}
                <button className="small" onClick={refreshSelected}>Refresh data</button>
              </div>
            </div>
          </div>
        )}
      </div>

      {showSearch && (
        <div className="modal-scrim" onClick={() => setShowSearch(false)}>
          <form className="modal" style={{ width: 420 }} onClick={(e) => e.stopPropagation()} onSubmit={doSearch}>
            <h2 style={{ marginBottom: 14 }}>Property lookup</h2>
            {searchError && (
              <div style={{ color: "var(--red)", fontSize: 12.5, marginBottom: 12 }}>
                {searchError}
              </div>
            )}
            <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
              <div><label>APN</label><input value={search.apn} onChange={(e) => setSearch({ ...search, apn: e.target.value })} /></div>
              <div><label>Address</label><input value={search.address} onChange={(e) => setSearch({ ...search, address: e.target.value })} /></div>
              <div style={{ display: "flex", gap: 8 }}>
                <div style={{ flex: 1 }}><label>County</label><input value={search.county} onChange={(e) => setSearch({ ...search, county: e.target.value })} /></div>
                <div style={{ width: 80 }}><label>State</label><input maxLength={2} value={search.state} onChange={(e) => setSearch({ ...search, state: e.target.value })} /></div>
              </div>
              <div style={{ display: "flex", gap: 10, justifyContent: "flex-end" }}>
                <button type="button" className="ghost" onClick={() => setShowSearch(false)}>Cancel</button>
                <button className="primary" type="submit">Search DataTree</button>
              </div>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}
