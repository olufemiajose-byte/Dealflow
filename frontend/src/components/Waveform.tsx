import { useEffect, useRef } from "react";

export default function Waveform() {
  const ref = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const canvas = ref.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    let frame = 0;
    let raf = 0;

    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const draw = () => {
      const dpr = window.devicePixelRatio || 1;
      const width = canvas.clientWidth;
      const height = canvas.clientHeight;
      canvas.width = Math.floor(width * dpr);
      canvas.height = Math.floor(height * dpr);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      ctx.clearRect(0, 0, width, height);

      const mid = height / 2;
      const particles = Math.max(90, Math.floor(width / 7));
      for (let i = 0; i < particles; i += 1) {
        const t = i / (particles - 1);
        const x = t * width;
        const envelope = Math.sin(Math.PI * t) ** 1.15;
        const wave =
          Math.sin(t * 18 + frame * 0.035) * 10 +
          Math.sin(t * 41 + frame * 0.02) * 5 +
          Math.sin(t * 7 - frame * 0.015) * 7;
        const y = mid + wave * envelope;
        const alpha = 0.08 + envelope * 0.55;
        ctx.beginPath();
        ctx.fillStyle = i % 5 === 0
          ? `rgba(232, 220, 200, ${alpha})`
          : `rgba(210, 210, 216, ${alpha * 0.85})`;
        ctx.arc(x, y, envelope > 0.35 ? 1.15 : 0.8, 0, Math.PI * 2);
        ctx.fill();
      }
      frame += 1;
      if (!reduce) raf = window.requestAnimationFrame(draw);
    };

    raf = window.requestAnimationFrame(draw);
    return () => window.cancelAnimationFrame(raf);
  }, []);

  return <canvas ref={ref} className="intel-waveform" aria-hidden="true" />;
}
