import { useEffect, useRef, useState } from 'react';
import { radarUrl } from '../api';
import type { Dust2Anchor, Dust2Package, Lang, PackageExampleRound } from '../types_dust2';

interface Props {
  pkg: Dust2Package | null;
  anchors: Dust2Anchor[];
  highlightRound: PackageExampleRound | null;
  activeVariantId: string | null;
  lang: Lang;
  showFlashes: boolean;
}

const NODE_COLORS: Record<string, { fill: string; stroke: string; line: string }> = {
  smoke: { fill: 'rgba(220,230,240,0.88)', stroke: '#ffffff', line: 'rgba(218,228,238,0.52)' },
  molotov: { fill: 'rgba(232,100,40,0.86)', stroke: '#ffd1b3', line: 'rgba(240,120,56,0.55)' },
  flash: { fill: 'rgba(255,232,130,0.82)', stroke: '#fff7d1', line: 'rgba(255,232,130,0.42)' },
};

export default function PackageOverlayCanvas({
  pkg,
  anchors,
  highlightRound,
  activeVariantId,
  lang,
  showFlashes,
}: Props) {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const imgRef = useRef<HTMLImageElement | null>(null);
  const [imgReady, setImgReady] = useState(0);

  useEffect(() => {
    const img = new Image();
    img.crossOrigin = 'anonymous';
    img.src = radarUrl('de_dust2');
    img.onload = () => {
      imgRef.current = img;
      setImgReady((n) => n + 1);
    };
  }, []);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    const W = 1024;
    const H = 1024;
    ctx.clearRect(0, 0, W, H);
    ctx.fillStyle = '#201f1c';
    ctx.fillRect(0, 0, W, H);
    if (imgRef.current) {
      ctx.globalAlpha = 0.94;
      ctx.drawImage(imgRef.current, 0, 0, W, H);
      ctx.globalAlpha = 1;
    }

    if (!pkg) return;

    const pool = activeVariantId
      ? pkg.examples.filter((r) => r.variant_id === activeVariantId)
      : pkg.examples;
    const rounds = highlightRound ? [highlightRound] : pool.slice(0, 12);

    for (const r of rounds) {
      for (const u of r.utilities) {
        if (u.type === 'flash' && !showFlashes) continue;
        const palette = NODE_COLORS[u.type] ?? NODE_COLORS.smoke;
        const isFocused = Boolean(highlightRound);

        ctx.save();
        ctx.strokeStyle = palette.line;
        ctx.lineWidth = isFocused ? 3.2 : 1.7;
        ctx.globalAlpha = isFocused ? 0.92 : 0.44;
        if (u.type === 'flash') ctx.setLineDash([7, 7]);
        ctx.beginPath();
        ctx.moveTo(u.fromX, u.fromY);
        const mx = (u.fromX + u.x) / 2;
        const my = (u.fromY + u.y) / 2 - (isFocused ? 18 : 10);
        ctx.quadraticCurveTo(mx, my, u.x, u.y);
        ctx.stroke();
        ctx.setLineDash([]);

        ctx.fillStyle = '#e89b4c';
        ctx.beginPath();
        ctx.arc(u.fromX, u.fromY, isFocused ? 6.5 : 3.5, 0, Math.PI * 2);
        ctx.fill();

        ctx.fillStyle = palette.fill;
        ctx.beginPath();
        ctx.arc(u.x, u.y, u.type === 'flash' ? (isFocused ? 10 : 6) : (isFocused ? 20 : 9), 0, Math.PI * 2);
        ctx.fill();
        if (isFocused) {
          ctx.strokeStyle = palette.stroke;
          ctx.lineWidth = 2.5;
          ctx.stroke();
        }
        ctx.restore();
      }
    }

    const activeVar = activeVariantId ? pkg.variants.find((v) => v.id === activeVariantId) : null;
    const sigSet = new Set(activeVar ? activeVar.top_nodes : pkg.sig_nodes);
    const activeAnchors = anchors.filter((a) => sigSet.has(a.id));
    for (const a of activeAnchors) {
      const palette = NODE_COLORS[a.type] ?? NODE_COLORS.smoke;
      ctx.save();
      ctx.beginPath();
      ctx.arc(a.x, a.y, a.type === 'smoke' ? 30 : 24, 0, Math.PI * 2);
      ctx.strokeStyle = palette.stroke;
      ctx.lineWidth = 3.5;
      ctx.stroke();
      ctx.fillStyle = a.type === 'smoke' ? 'rgba(215,226,236,0.22)' : 'rgba(240,108,42,0.22)';
      ctx.fill();

      const label = lang === 'zh' ? a.label_zh : a.label_en;
      ctx.font = '700 20px "PingFang SC", "Microsoft YaHei", Inter, sans-serif';
      const tw = ctx.measureText(label).width;
      const lx = Math.max(10, Math.min(W - tw - 22, a.x - tw / 2 - 8));
      const ly = Math.max(30, a.y - (a.type === 'smoke' ? 40 : 34));
      ctx.fillStyle = 'rgba(24, 22, 19, 0.86)';
      ctx.beginPath();
      ctx.roundRect(lx, ly - 22, tw + 16, 28, 6);
      ctx.fill();
      ctx.fillStyle = '#fffdf8';
      ctx.fillText(label, lx + 8, ly - 1);
      ctx.restore();
    }
  }, [pkg, anchors, highlightRound, activeVariantId, lang, showFlashes, imgReady]);

  return (
    <div className="relative aspect-square w-full overflow-hidden rounded-lg border border-[var(--border-strong)] bg-[var(--radar-frame)]">
      <canvas ref={canvasRef} width={1024} height={1024} className="block h-full w-full" />
      <div className="pointer-events-none absolute bottom-3 left-3 flex flex-wrap items-center gap-3 rounded-md bg-[#201f1c]/82 px-3 py-1.5 text-xs text-[#f4efe6]">
        <span className="inline-flex items-center gap-1.5">
          <span className="inline-block h-2.5 w-2.5 rounded-full bg-[#e89b4c]" />
          {lang === 'zh' ? '投掷点' : 'Throw'}
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="inline-block h-2.5 w-2.5 rounded-full bg-[#dce6f0]" />
          {lang === 'zh' ? '烟雾落点' : 'Smoke'}
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="inline-block h-2.5 w-2.5 rounded-full bg-[#e86428]" />
          {lang === 'zh' ? '燃烧瓶' : 'Molotov'}
        </span>
        {showFlashes ? (
          <span className="inline-flex items-center gap-1.5">
            <span className="inline-block h-2.5 w-2.5 rounded-full bg-[#ffe882]" />
            {lang === 'zh' ? '闪光' : 'Flash'}
          </span>
        ) : null}
      </div>
    </div>
  );
}
