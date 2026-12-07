export type DataSource = "live" | "demo" | "unverified" | "unavailable";

export interface PropertyDetailData {
  id?: string;
  apn?: string | null;
  address?: string | null;
  county?: string | null;
  state?: string | null;
  acreage?: number | null;
  owner_name?: string | null;
  owner_mailing_address?: string | null;
  assessed_value?: number | null;
  last_sale_price?: number | null;
  last_sale_date?: string | null;
  legal_description?: string | null;
  flood_zone?: string | null;
  wetlands?: boolean | null;
  slope_flag?: string | null;
  data_source?: DataSource;
  data_source_note?: string | null;
  data_next_step?: string | null;
  environmental_source?: DataSource;
  environmental_notes?: string | null;
  environmental_next_step?: string | null;
}

export interface EnvironmentalData {
  source?: DataSource;
  flood_zone?: string | null;
  wetlands?: boolean | null;
  slope_flag?: string | null;
  utilities?: Record<string, unknown>;
  notes?: string | null;
  next_step?: string | null;
}

export function SourceBadge({
  source,
  kind = "property",
}: {
  source?: DataSource | string | null;
  kind?: "property" | "environmental";
}) {
  if (source === "live") {
    return <span className="pill">{kind === "property" ? "Live DataTree" : "Verified environmental"}</span>;
  }
  if (source === "demo") {
    return <span className="pill amber">Demo data</span>;
  }
  if (source === "unavailable") {
    return (
      <span className="pill amber">
        {kind === "property" ? "Live data unavailable" : "Environmental unavailable"}
      </span>
    );
  }
  return <span className="pill dim">Unverified</span>;
}

export function PropertyOverviewPanel({ property }: { property: PropertyDetailData }) {
  const source = property.data_source || "unverified";
  return (
    <div>
      <div style={{ marginBottom: 10 }}>
        <SourceBadge source={source} kind="property" />
        {source !== "live" && (property.data_source_note || property.data_next_step) && (
          <div style={{ fontSize: 12, color: source === "demo" ? "var(--amber)" : "var(--text-dim)", marginTop: 6 }}>
            {property.data_source_note && <div>{property.data_source_note}</div>}
            {property.data_next_step && (
              <div style={{ color: "var(--text-dim)", marginTop: 3 }}>
                Next step: {property.data_next_step}
              </div>
            )}
          </div>
        )}
      </div>
      <div style={{ fontSize: 13, display: "grid", gridTemplateColumns: "auto 1fr", gap: "5px 14px" }}>
        <span style={{ color: "var(--text-dim)" }}>Acreage</span>
        <span>{property.acreage ?? "Unavailable"}</span>
        <span style={{ color: "var(--text-dim)" }}>Owner</span>
        <span>{property.owner_name || "Unavailable"}</span>
        <span style={{ color: "var(--text-dim)" }}>Mailing</span>
        <span>{property.owner_mailing_address || "Unavailable"}</span>
        <span style={{ color: "var(--text-dim)" }}>Assessed</span>
        <span>{property.assessed_value ? `$${Number(property.assessed_value).toLocaleString()}` : "Unavailable"}</span>
        <span style={{ color: "var(--text-dim)" }}>Last sale</span>
        <span>
          {property.last_sale_price
            ? `$${Number(property.last_sale_price).toLocaleString()} (${property.last_sale_date || "date unavailable"})`
            : "Unavailable"}
        </span>
        <span style={{ color: "var(--text-dim)" }}>Legal</span>
        <span>{property.legal_description || "Unavailable"}</span>
      </div>
    </div>
  );
}

export function EnvironmentalPanel({ env }: { env: EnvironmentalData | null }) {
  if (!env) return <div className="empty">Loading environmental data.</div>;
  const source = env.source || "unavailable";
  if (source === "unavailable") {
    return (
      <div>
        <div style={{ marginBottom: 8 }}>
          <SourceBadge source="unavailable" kind="environmental" />
        </div>
        <div style={{ fontSize: 12.5, color: "var(--text-dim)" }}>
          {env.notes || "Live environmental data is unavailable."}
        </div>
        {env.next_step && (
          <div style={{ fontSize: 12, color: "var(--text-dim)", marginTop: 6 }}>
            Next step: {env.next_step}
          </div>
        )}
      </div>
    );
  }

  return (
    <div>
      <div style={{ marginBottom: 8 }}>
        <SourceBadge source={source} kind="environmental" />
      </div>
      <div style={{ display: "flex", gap: 6, flexWrap: "wrap", marginBottom: 10 }}>
        {env.flood_zone ? (
          <span className={`pill ${["A", "AE", "VE"].includes(env.flood_zone) ? "red" : ""}`}>
            Flood {env.flood_zone}
          </span>
        ) : (
          <span className="pill dim">Flood: unavailable</span>
        )}
        {env.wetlands !== null && env.wetlands !== undefined ? (
          <span className={`pill ${env.wetlands ? "amber" : "dim"}`}>
            {env.wetlands ? "Wetlands flagged" : "No wetlands flag"}
          </span>
        ) : (
          <span className="pill dim">Wetlands: unavailable</span>
        )}
        {env.slope_flag ? (
          <span className={`pill ${env.slope_flag === "steep" ? "amber" : "dim"}`}>
            Slope: {env.slope_flag}
          </span>
        ) : (
          <span className="pill dim">Slope: unavailable</span>
        )}
      </div>
      {env.notes && <div style={{ fontSize: 12.5, color: "var(--text-dim)" }}>{env.notes}</div>}
      {env.next_step && (
        <div style={{ fontSize: 12, color: "var(--text-dim)", marginTop: 6 }}>
          Next step: {env.next_step}
        </div>
      )}
    </div>
  );
}

export function DealPropertyCard({ property }: { property: PropertyDetailData }) {
  const dataSource = property.data_source || "unverified";
  const envSource = property.environmental_source || "unavailable";
  const envUnavailable = envSource === "unavailable";

  return (
    <div className="card" style={{ marginBottom: 14 }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 8, marginBottom: 10 }}>
        <h3>Property</h3>
        <SourceBadge source={dataSource} kind="property" />
      </div>
      {dataSource !== "live" && (property.data_source_note || property.data_next_step) && (
        <div style={{ fontSize: 12, color: dataSource === "demo" ? "var(--amber)" : "var(--text-dim)", marginBottom: 10 }}>
          {property.data_source_note && <div>{property.data_source_note}</div>}
          {property.data_next_step && (
            <div style={{ color: "var(--text-dim)", marginTop: 2 }}>Next step: {property.data_next_step}</div>
          )}
        </div>
      )}
      <div style={{ fontSize: 13.5, display: "grid", gridTemplateColumns: "1fr 1fr", gap: 6 }}>
        <span style={{ color: "var(--text-dim)" }}>APN</span>
        <span>{property.apn || "Unavailable"}</span>
        <span style={{ color: "var(--text-dim)" }}>Acreage</span>
        <span>{property.acreage ?? "Unavailable"}</span>
        <span style={{ color: "var(--text-dim)" }}>Owner</span>
        <span>{property.owner_name || "Unavailable"}</span>
        <span style={{ color: "var(--text-dim)" }}>Assessed</span>
        <span>{property.assessed_value ? `$${Number(property.assessed_value).toLocaleString()}` : "Unavailable"}</span>
        <span style={{ color: "var(--text-dim)" }}>Flood zone</span>
        <span>{envUnavailable ? "Unavailable" : property.flood_zone || "Unavailable"}</span>
        <span style={{ color: "var(--text-dim)" }}>Wetlands</span>
        <span>
          {envUnavailable || property.wetlands === null || property.wetlands === undefined
            ? "Unavailable"
            : property.wetlands
              ? "Flagged"
              : "No flag"}
        </span>
        <span style={{ color: "var(--text-dim)" }}>Slope</span>
        <span>{envUnavailable ? "Unavailable" : property.slope_flag || "Unavailable"}</span>
      </div>
      <div style={{ marginTop: 10, paddingTop: 8, borderTop: "1px solid var(--border)", fontSize: 12 }}>
        <SourceBadge source={envSource} kind="environmental" />
        {envSource !== "live" && property.environmental_notes && (
          <div style={{ color: "var(--text-dim)", marginTop: 4 }}>{property.environmental_notes}</div>
        )}
        {property.environmental_next_step && (
          <div style={{ color: "var(--text-dim)", marginTop: 3 }}>
            Next step: {property.environmental_next_step}
          </div>
        )}
      </div>
    </div>
  );
}
