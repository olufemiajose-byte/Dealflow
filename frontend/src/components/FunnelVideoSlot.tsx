import { useState } from "react";
import type { FunnelVideoSlotConfig } from "../data/funnelMedia";

function isEmbed(src: string) {
  return /youtube\.com|youtu\.be|vimeo\.com|player\./i.test(src);
}

function embedSrc(src: string) {
  const yt = src.match(/(?:youtu\.be\/|v=)([\w-]{6,})/);
  if (yt) return `https://www.youtube.com/embed/${yt[1]}`;
  const vm = src.match(/vimeo\.com\/(\d+)/);
  if (vm) return `https://player.vimeo.com/video/${vm[1]}`;
  return src;
}

function VideoPreview({
  slot,
  onOpen,
  cinematic,
}: {
  slot: FunnelVideoSlotConfig;
  onOpen: () => void;
  cinematic?: boolean;
}) {
  return (
    <button
      type="button"
      className={`video-preview${cinematic ? " video-preview-cinematic" : ""}`}
      onClick={onOpen}
      aria-label={`Preview ${slot.title}`}
    >
      {slot.poster ? <img src={slot.poster} alt="" /> : null}
      <span className="video-preview-chrome" aria-hidden="true">
        <span>DealFlow</span>
        <span>{slot.duration}</span>
      </span>
      {cinematic && (
        <span className="video-preview-stage" aria-hidden="true">
          <span className="video-preview-brief">
            <small>Sample preview</small>
            <strong>Good morning.</strong>
            <em>Unsold estimates sat past 14 days with no dated follow-up.</em>
          </span>
        </span>
      )}
      <span className="video-preview-wave" aria-hidden="true">
        {Array.from({ length: cinematic ? 28 : 16 }, (_, i) => (
          <i key={i} style={{ animationDelay: `${i * 0.07}s` }} />
        ))}
      </span>
      <span className="video-play" aria-hidden="true">
        <svg width="22" height="22" viewBox="0 0 24 24" fill="currentColor">
          <path d="M8 5.5v13l11-6.5L8 5.5z" />
        </svg>
      </span>
      <span className="video-preview-title">{slot.title}</span>
      <span className="video-duration">{slot.duration}</span>
      {cinematic && (
        <span className="video-preview-chapters">
          {slot.chapterBullets.map((item) => (
            <em key={item}>{item}</em>
          ))}
        </span>
      )}
    </button>
  );
}

export default function FunnelVideoSlot({
  slot,
  kicker,
  layout = "split",
}: {
  slot: FunnelVideoSlotConfig;
  kicker?: string;
  layout?: "split" | "hero";
}) {
  const [open, setOpen] = useState(false);
  const hasVideo = Boolean(slot.src);
  const cinematic = layout === "hero";

  return (
    <article className={`video-theater${cinematic ? " video-theater-hero" : ""}`}>
      <div className="video-theater-frame">
        {hasVideo && slot.src && !isEmbed(slot.src) ? (
          <video controls poster={slot.poster} preload="metadata">
            <source src={slot.src} />
          </video>
        ) : hasVideo && slot.src ? (
          <iframe
            title={slot.title}
            src={embedSrc(slot.src)}
            allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture"
            allowFullScreen
          />
        ) : (
          <VideoPreview slot={slot} cinematic={cinematic} onOpen={() => setOpen(true)} />
        )}
      </div>
      <div className="video-theater-copy">
        {kicker && <p className="public-kicker">{kicker}</p>}
        <h3>{slot.title}</h3>
        <p>{slot.caption}</p>
        <ol>
          {slot.chapterBullets.map((item) => <li key={item}>{item}</li>)}
        </ol>
      </div>
      {open && !hasVideo && (
        <div className="video-modal" role="dialog" aria-modal="true" aria-label={slot.title}>
          <div className="video-modal-card">
            <p className="public-kicker">Faceless product walkthrough</p>
            <h3>{slot.title}</h3>
            <p>This is a preview. The chapters below show what the walkthrough covers.</p>
            <ol>
              {slot.chapterBullets.map((item) => <li key={item}>{item}</li>)}
            </ol>
            <button type="button" className="primary public-btn" onClick={() => setOpen(false)}>Close</button>
          </div>
        </div>
      )}
    </article>
  );
}

export function UseCaseVideoTabs({ slots }: { slots: readonly FunnelVideoSlotConfig[] }) {
  const [active, setActive] = useState(0);
  const slot = slots[active] || slots[0];
  return (
    <div className="usecase-video">
      <div className="usecase-video-tabs" role="tablist" aria-label="Use case demos">
        {slots.map((item, i) => (
          <button
            key={item.id}
            type="button"
            role="tab"
            aria-selected={i === active}
            className={i === active ? "on" : ""}
            onClick={() => setActive(i)}
          >
            {item.title}
          </button>
        ))}
      </div>
      <FunnelVideoSlot slot={slot} />
    </div>
  );
}
