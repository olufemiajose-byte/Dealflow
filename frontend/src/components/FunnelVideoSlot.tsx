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

export default function FunnelVideoSlot({
  slot,
  kicker,
}: {
  slot: FunnelVideoSlotConfig;
  kicker?: string;
}) {
  const [open, setOpen] = useState(false);
  const hasVideo = Boolean(slot.src);

  return (
    <article className="video-theater">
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
          <button
            type="button"
            className="video-preview"
            onClick={() => setOpen(true)}
            aria-label={`Preview ${slot.title}`}
          >
            {slot.poster ? <img src={slot.poster} alt="" /> : null}
            <span className="video-preview-wave" aria-hidden="true">
              {Array.from({ length: 16 }, (_, i) => (
                <i key={i} style={{ animationDelay: `${i * 0.08}s` }} />
              ))}
            </span>
            <span className="video-play" aria-hidden="true">
              <svg width="22" height="22" viewBox="0 0 24 24" fill="currentColor">
                <path d="M8 5.5v13l11-6.5L8 5.5z" />
              </svg>
            </span>
            <span className="video-duration">{slot.duration}</span>
          </button>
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
            <p>Drop the video URL in <code>funnelMedia.ts</code> and this frame becomes a live player.</p>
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
