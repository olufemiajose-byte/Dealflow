import ProviderLogo from "./ProviderLogo";

export function IcebergGraphic() {
  return (
    <figure className="gfx-iceberg" aria-label="Generic tools sit above the water. DealFlow works below it.">
      <svg viewBox="0 0 520 340" role="img">
        <defs>
          <linearGradient id="iceTip" x1="0" x2="0" y1="0" y2="1">
            <stop offset="0%" stopColor="#3a3934" />
            <stop offset="100%" stopColor="#1a1a1c" />
          </linearGradient>
          <linearGradient id="iceMass" x1="0" x2="1" y1="0" y2="1">
            <stop offset="0%" stopColor="#2a2924" />
            <stop offset="55%" stopColor="#161614" />
            <stop offset="100%" stopColor="#0e0e10" />
          </linearGradient>
          <linearGradient id="waterGlow" x1="0" x2="1">
            <stop offset="0%" stopColor="rgba(244,241,234,0)" />
            <stop offset="50%" stopColor="rgba(244,241,234,0.55)" />
            <stop offset="100%" stopColor="rgba(244,241,234,0)" />
          </linearGradient>
        </defs>
        <rect width="520" height="340" fill="#0c0c0e" />
        <path d="M228 118 L246 78 L262 52 L278 74 L298 118 Z" fill="url(#iceTip)" stroke="rgba(244,241,234,0.4)" />
        <path d="M78 132 L150 118 L228 118 L298 118 L372 126 L446 158 L478 214 L452 268 L408 318 L332 332 L248 326 L168 334 L108 300 L64 246 L58 178 Z" fill="url(#iceMass)" stroke="rgba(244,241,234,0.34)" />
        <path d="M150 118 L196 176 L246 128 L298 118" fill="none" stroke="rgba(244,241,234,0.18)" />
        <path d="M118 214 L188 186 L262 222 L348 190 L418 246" fill="none" stroke="rgba(244,241,234,0.14)" />
        <path d="M168 286 L246 268 L318 292" fill="none" stroke="rgba(244,241,234,0.12)" />
        <g className="iceberg-nodes" fill="none" stroke="rgba(244,241,234,0.28)">
          <circle cx="168" cy="188" r="5" fill="#F4F1EA" />
          <circle cx="248" cy="176" r="5" fill="#F4F1EA" />
          <circle cx="332" cy="196" r="5" fill="#F4F1EA" />
          <circle cx="206" cy="248" r="5" fill="#c9b89a" />
          <circle cx="304" cy="262" r="5" fill="#c9b89a" />
          <path d="M168 188 L248 176 L332 196 L304 262 L206 248 Z" />
        </g>
        <g className="waterline">
          <path d="M0 128 C 60 118, 110 138, 170 128 S 280 118, 340 128 S 450 138, 520 128" fill="none" stroke="url(#waterGlow)" strokeWidth="3" />
          <path d="M0 134 C 70 146, 120 124, 190 134 S 300 146, 370 134 S 470 124, 520 134" fill="none" stroke="rgba(244,241,234,0.18)" strokeWidth="1.5" />
        </g>
      </svg>
      <figcaption>
        <p><strong>Above the water.</strong> Generic tools wait for you to ask, guess from the web, and forget tomorrow.</p>
        <p><strong>Below the water.</strong> Your real books · Your CRM and pipeline · Your ad accounts · Your team’s follow-up · Real fixes tracked to cash.</p>
      </figcaption>
    </figure>
  );
}

const FUNNEL_BARS = [
  ["120 Leads", 100, false],
  ["36 Qualified · 30%", 72, false],
  ["25 Proposals · 70%", 58, true],
  ["8 Closed · 32%", 34, false],
] as const;

export function FunnelWaterfall() {
  return (
    <figure className="gfx-waterfall" aria-label="Illustrative funnel math">
      <p className="sample-tag">Sample preview · illustrative math</p>
      {FUNNEL_BARS.map(([label, width, broken]) => (
        <div key={label} className={`waterfall-row${broken ? " broken" : ""}`}>
          <span>{label}</span>
          <div className="waterfall-track">
            <i style={{ width: `${width}%` }} />
          </div>
          {broken && <em>Fix this stage first</em>}
        </div>
      ))}
      <ol className="phase-rail">
        <li><span>Weeks 1–4</span> Fix the leak</li>
        <li><span>Weeks 5–8</span> Scale what held</li>
        <li><span>Weeks 9–12</span> Add the next lever</li>
      </ol>
    </figure>
  );
}

const HUBS = [
  ["stripe", "Stripe", 70, 48],
  ["quickbooks", "QuickBooks", 250, 28],
  ["hubspot", "HubSpot", 430, 52],
  ["gohighlevel", "GoHighLevel", 78, 250],
  ["meta_ads", "Meta Ads", 250, 278],
  ["gmail", "Gmail", 428, 248],
] as const;

export function HubSpokeDiagram() {
  return (
    <figure className="gfx-hub" aria-label="Your tools connect into DealFlow">
      <svg viewBox="0 0 500 310" aria-hidden="true">
        {HUBS.map(([id, name, x, y]) => (
          <g key={id}>
            <path
              className="hub-path"
              d={`M${x} ${y} C ${(x + 250) / 2} ${y}, ${(x + 250) / 2} 155, 250 155`}
            />
            <circle cx={x} cy={y} r="7" className="hub-node" />
            <text x={x} y={y > 155 ? y + 22 : y - 14} textAnchor="middle" className="hub-label">{name}</text>
          </g>
        ))}
        {HUBS.map(([id, , x, y], i) => (
          <circle key={`${id}-dot`} className="hub-dot" r="3.5" cx={x} cy={y}>
            <animateMotion dur={`${2.8 + i * 0.25}s`} repeatCount="indefinite" path={`M${x} ${y} C ${(x + 250) / 2} ${y}, ${(x + 250) / 2} 155, 250 155`} />
          </circle>
        ))}
        <circle cx="250" cy="155" r="34" className="hub-core" />
        <text x="250" y="160" textAnchor="middle">DF</text>
      </svg>
      <div className="hub-logos">
        {HUBS.map(([id, name]) => (
          <span key={id}><ProviderLogo provider={id} badge /> {name}</span>
        ))}
      </div>
      <p className="hub-note">Reads first. Writes wait for your yes.</p>
    </figure>
  );
}

export function MessageThread({
  status = "Watching your numbers",
  lines,
}: {
  status?: string;
  lines: { who: "dealflow" | "owner"; text: string }[];
}) {
  return (
    <div className="sms-live">
      <p className="sms-status"><i /> {status}</p>
      {lines.map((line, i) => (
        <p key={line.text} className={`sms-bubble ${line.who}`} style={{ animationDelay: `${i * 0.18}s` }}>
          {line.text}
        </p>
      ))}
    </div>
  );
}

const PILLARS = [
  ["Offers & Pricing", false],
  ["Cash & Profit", false],
  ["Marketing & Funnels", false],
  ["Sales & Follow-Up", true],
  ["Delivery & Team", false],
] as const;

export function DoctorScan() {
  return (
    <figure className="gfx-doctor" aria-label="Five-part business health check">
      <div className="doctor-scan" aria-hidden="true" />
      {PILLARS.map(([label, hit]) => (
        <div key={label} className={`doctor-pillar${hit ? " hit" : ""}`}>
          <span>{label}</span>
          {hit ? <em>Fix this first</em> : <em>Checked</em>}
        </div>
      ))}
    </figure>
  );
}

const EVIDENCE = [
  ["Mobile form broke completion", "Confirmed cause", 92, "hit"],
  ["Sales conversion fell", "Ruled out", 28, "out"],
  ["Tracking is incomplete", "Needs check", 54, "wait"],
  ["Traffic mix alone explains it", "Ruled out", 22, "out"],
] as const;

export function EvidenceScorecard() {
  return (
    <figure className="gfx-evidence" aria-label="Four possible reasons, checked">
      {EVIDENCE.map(([label, status, width, tone]) => (
        <div key={label} className={`evidence-bar ${tone}`}>
          <div>
            <strong>{label}</strong>
            <span>{status}</span>
          </div>
          <i style={{ width: `${width}%` }} />
        </div>
      ))}
    </figure>
  );
}

export function ResearchRadar() {
  return (
    <figure className="gfx-radar" aria-label="Public competitor research feeding an executive brief">
      <svg viewBox="0 0 280 220" aria-hidden="true">
        <circle cx="140" cy="110" r="78" />
        <circle cx="140" cy="110" r="48" />
        <circle cx="140" cy="110" r="18" />
        <path className="radar-sweep" d="M140 110 L140 32 A78 78 0 0 1 208 78 Z" />
        <circle cx="78" cy="62" r="4" />
        <circle cx="206" cy="58" r="4" />
        <circle cx="72" cy="158" r="4" />
        <circle cx="214" cy="154" r="4" />
      </svg>
      <ul>
        <li>Competitor ads</li>
        <li>Pricing pages</li>
        <li>Buyer reviews</li>
        <li>Search trends</li>
      </ul>
      <article>
        <p className="sample-tag">Executive brief</p>
        <p>Public offers, ads, and buyer language, logged for the owner. Private competitor systems are never claimed.</p>
      </article>
    </figure>
  );
}

export function VoiceCallCard() {
  return (
    <figure className="gfx-call" aria-label="Sample executive call">
      <div className="call-top">
        <span>DealFlow call</span>
        <em>04:18</em>
      </div>
      <div className="call-wave" aria-hidden="true">
        {Array.from({ length: 16 }, (_, i) => (
          <i key={i} style={{ animationDelay: `${i * 0.07}s` }} />
        ))}
      </div>
      <p>Collections fell after Tuesday’s mobile release. Ad spend is unchanged. I prepared the follow-up and I am waiting on your yes before any customer is contacted.</p>
      <div className="call-controls">
        <button type="button">Mute</button>
        <button type="button">Speaker</button>
        <button type="button">End</button>
      </div>
    </figure>
  );
}

export function AwardPlaques({ marks }: { marks: readonly string[] }) {
  return (
    <div className="award-plaques">
      {marks.map((mark, i) => (
        <article key={mark} className="award-plaque">
          <span>{String(i + 1).padStart(2, "0")}</span>
          <strong>{mark}</strong>
        </article>
      ))}
    </div>
  );
}

export function CostScaleBar() {
  return (
    <figure className="cost-scale" aria-label="Senior hire cost compared with DealFlow membership">
      <div>
        <p>Senior hire · $120K–$250K / yr</p>
        <div className="cost-track"><i className="hire" /></div>
      </div>
      <div>
        <p>DealFlow membership · $12K / yr</p>
        <div className="cost-track"><i className="member" /></div>
      </div>
    </figure>
  );
}
