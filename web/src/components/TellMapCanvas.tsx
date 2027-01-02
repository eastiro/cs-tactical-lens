import { useEffect, useRef, useState } from 'react';
import { radarUrl } from '../api';
import type { Lang, TellVisualResponse } from '../types_dust2';

interface Props {
  visual: TellVisualResponse | null;
  mode: 'tp' | 'fp';
  loading: boolean;
  lang: Lang;
}

const SITE_POS: Record<'A' | 'B', { x: number; y: number }> = {
  A: { x: 806, y: 173 },
  B: { x: 185, y: 170 },
};

const ARC_COLOR: Record<string, string> = {
  smoke: 'rgba(220,232,245,0.78)',
  molotov: 'rgba(235,108,42,0.82)',
  flash: 'rgba(255,230,120,0.72)',
};

export default function TellMapCanvas({ visual, mode, loading, lang }: Props) {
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
      ctx.globalAlpha = 0.92;
      ctx.drawImage(imgRef.current, 0, 0, W, H);
      ctx.globalAlpha = 1;
    }

    if (!visual) return;

    const site = SITE_POS[visual.target_site];
    const isTp = mode === 'tp';

    // 1. Highlight target bombsite ring (where the execute hits 8-28s later)
    ctx.save();
    ctx.beginPath();
    ctx.arc(site.x, site.y, 74, 0, Math.PI * 2);
    ctx.fillStyle = visual.target_site === 'A' ? 'rgba(218,125,44,0.20)' : 'rgba(65,135,205,0.22)';
    ctx.fill();
    ctx.lineWidth = 4;
    ctx.setLineDash([12, 8]);
    ctx.strokeStyle = visual.target_site === 'A' ? '#e89543' : '#5aa6eb';
    ctx.stroke();
    ctx.setLineDash([]);
    ctx.font = '800 32px Inter, sans-serif';
    ctx.fillStyle = '#fffdf8';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText(visual.target_site, site.x, site.y);
    ctx.restore();

    // 2. Highlight upstream staging zones (for positioning / combo tells)
    for (const z of visual.zones) {
      ctx.save();
      const zw = Math.max(40, z.x1 - z.x0);
      const zh = Math.max(40, z.y1 - z.y0);
      ctx.fillStyle = isTp ? 'rgba(232,149,67,0.22)' : 'rgba(200,90,82,0.16)';
      ctx.strokeStyle = isTp ? '#f2a44e' : '#d96c64';
      ctx.lineWidth = 3;
      ctx.beginPath();
      ctx.roundRect(z.x0, z.y0, zw, zh, 18);
      ctx.fill();
      ctx.stroke();

      // Dashed vector arrow toward target bombsite
      ctx.strokeStyle = isTp ? 'rgba(242,164,78,0.68)' : 'rgba(217,108,100,0.45)';
      ctx.lineWidth = 3.5;
      ctx.setLineDash([10, 9]);
      ctx.beginPath();
      ctx.moveTo(z.cx, z.cy);
      const mx = (z.cx + site.x) / 2;
      const my = (z.cy + site.y) / 2 - 22;
      ctx.quadraticCurveTo(mx, my, site.x, site.y + 42);
      ctx.stroke();
      ctx.setLineDash([]);

      // Label pill
      const lbl = lang === 'zh' ? z.label_zh : z.label_en;
      ctx.font = '700 20px "PingFang SC", "Microsoft YaHei", Inter, sans-serif';
      const tw = ctx.measureText(lbl).width;
      const lx = Math.max(12, Math.min(W - tw - 28, z.cx - tw / 2 - 8));
      const ly = Math.max(36, z.y0 - 10);
      ctx.fillStyle = 'rgba(24,22,19,0.88)';
      ctx.beginPath();
      ctx.roundRect(lx, ly - 24, tw + 16, 28, 6);
      ctx.fill();
      ctx.fillStyle = '#ffd9ab';
      ctx.textAlign = 'left';
      ctx.textBaseline = 'alphabetic';
      ctx.fillText(lbl, lx + 8, ly - 3);
      ctx.restore();
    }

    // 3. Draw real sampled T-player positions inside [t-28s, t-8s)
    const pts = isTp ? visual.tp_points : visual.fp_points;
    for (const p of pts) {
      ctx.save();
      const strong = visual.zones.length === 0 || p.in_focus;
      ctx.beginPath();
      ctx.arc(p.x, p.y, strong ? 9.5 : 6, 0, Math.PI * 2);
      ctx.fillStyle = isTp
        ? strong
          ? 'rgba(242,164,78,0.90)'
          : 'rgba(242,164,78,0.34)'
        : strong
        ? 'rgba(222,104,96,0.84)'
        : 'rgba(210,198,185,0.28)';
      ctx.fill();
      if (strong) {
        ctx.strokeStyle = '#201f1c';
        ctx.lineWidth = 2;
        ctx.stroke();
      }
      ctx.restore();
    }

    // 4. Draw real upstream utility throw -> land arcs from those rounds
    const arcs = isTp ? visual.tp_arcs : visual.fp_arcs;
    for (const a of arcs) {
      ctx.save();
      const stroke = ARC_COLOR[a.type] ?? 'rgba(220,232,245,0.6)';
      const emphasized = Boolean(a.anchor_id);
      ctx.strokeStyle = stroke;
      ctx.lineWidth = emphasized ? 3.2 : 1.5;
      ctx.globalAlpha = emphasized ? 0.92 : 0.42;
      if (a.type === 'flash') ctx.setLineDash([7, 7]);
      ctx.beginPath();
      ctx.moveTo(a.fromX, a.fromY);
      ctx.quadraticCurveTo((a.fromX + a.x) / 2, (a.fromY + a.y) / 2 - 14, a.x, a.y);
      ctx.stroke();
      ctx.setLineDash([]);
      ctx.fillStyle = stroke;
      ctx.beginPath();
      ctx.arc(a.x, a.y, emphasized ? 11 : 5, 0, Math.PI * 2);
      ctx.fill();
      ctx.restore();
    }

    // 5. Highlight canonical upstream utility anchor rings
    for (const a of visual.anchors) {
      ctx.save();
      ctx.beginPath();
      ctx.arc(a.x, a.y, 32, 0, Math.PI * 2);
      ctx.strokeStyle = a.type === 'molotov' ? '#ff9f5a' : a.type === 'flash' ? '#fff09c' : '#ffffff';
      ctx.lineWidth = 4;
      ctx.stroke();
      ctx.fillStyle =
        a.type === 'molotov'
          ? 'rgba(235,108,42,0.24)'
          : a.type === 'flash'
          ? 'rgba(255,230,120,0.20)'
          : 'rgba(220,232,245,0.24)';
      ctx.fill();

      // Dashed vector from utility to target site
      ctx.strokeStyle = 'rgba(255,253,248,0.5)';
      ctx.lineWidth = 2.6;
      ctx.setLineDash([8, 9]);
      ctx.beginPath();
      ctx.moveTo(a.x, a.y);
      ctx.lineTo(site.x, site.y + 42);
      ctx.stroke();
      ctx.setLineDash([]);

      const lbl = lang === 'zh' ? a.label_zh : a.label_en;
      ctx.font = '700 20px "PingFang SC", "Microsoft YaHei", Inter, sans-serif';
      const tw = ctx.measureText(lbl).width;
      const lx = Math.max(12, Math.min(W - tw - 28, a.x - tw / 2 - 8));
      const ly = Math.max(36, a.y - 40);
      ctx.fillStyle = 'rgba(24,22,19,0.9)';
      ctx.beginPath();
      ctx.roundRect(lx, ly - 22, tw + 16, 28, 6);
      ctx.fill();
      ctx.fillStyle = '#fffdf8';
      ctx.textAlign = 'left';
      ctx.textBaseline = 'alphabetic';
      ctx.fillText(lbl, lx + 8, ly - 1);
      ctx.restore();
    }
  }, [visual, mode, lang, imgReady]);

  return (
    <div className="relative aspect-square w-full overflow-hidden rounded-lg border border-[var(--border-strong)] bg-[var(--radar-frame)]">
      <canvas ref={canvasRef} width={1024} height={1024} className="block h-full w-full" />
      {loading ? (
        <div className="absolute inset-0 flex items-center justify-center bg-[#201f1c]/45 text-xs font-medium text-[#f4efe6]">
          {lang === 'zh' ? '加载前置分布…' : 'Loading overlay…'}
        </div>
      ) : null}
      <div className="pointer-events-none absolute bottom-2.5 left-2.5 flex flex-wrap items-center gap-2.5 rounded-md bg-[#201f1c]/84 px-2.5 py-1 text-xs text-[#f4efe6]">
        <span className="inline-flex items-center gap-1">
          <span
            className="inline-block h-2.5 w-2.5 rounded-full"
            style={{ background: mode === 'tp' ? '#f2a44e' : '#de6860' }}
          />
          {mode === 'tp'
            ? lang === 'zh'
              ? '命中局 T 站位'
              : 'TP T positions'
            : lang === 'zh'
            ? '误报局 T 站位'
            : 'FP T positions'}
        </span>
        <span className="inline-flex items-center gap-1">
          <span className="inline-block h-2.5 w-2.5 rounded-full bg-[#dce6f0]" />
          {lang === 'zh' ? '前置道具' : 'Opener util'}
        </span>
        <span className="inline-flex items-center gap-1">
          <span className="inline-block h-2.5 w-2.5 rounded-full border border-dashed border-[#5aa6eb]" />
          {lang === 'zh' ? '8–28s 后落点' : 'Target site'}
        </span>
      </div>
    </div>
  );
}
