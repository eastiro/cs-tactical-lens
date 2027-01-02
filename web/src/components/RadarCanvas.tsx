import { useEffect, useRef, useState } from 'react';
import { radarUrl } from '../api';
import type { Lang, ReplayPlayer, ReplayUtility, RoundReplayResponse } from '../types';

interface Props {
  replay: RoundReplayResponse;
  time: number;
  lang: Lang;
  showTrails: boolean;
  showKills: boolean;
  showUtility: boolean;
  showNames: boolean;
}

const COLORS = {
  T: '#e89b4c',
  CT: '#5ea6e8',
  kill: '#e05753',
  smoke: '#c4cdd6',
  flash: '#fff3a1',
  molotov: '#ff6f2c',
  he: '#ffaa45',
  decoy: '#b99ce0',
};

// Deterministic pseudo-random helper so scrubbing to any timestamp renders the exact same fire/blast shape.
function hash01(seed: number): number {
  const x = Math.sin(seed * 12.9898 + 78.233) * 43758.5453;
  return x - Math.floor(x);
}

export function samplePlayerPath(
  path: [number, number, number, number][],
  time: number
): { x: number; y: number; hp: number } | null {
  if (!path.length || time < path[0][0]) return null;
  let lo = 0;
  let hi = path.length - 1;
  while (lo < hi) {
    const mid = Math.ceil((lo + hi) / 2);
    if (path[mid][0] <= time) lo = mid;
    else hi = mid - 1;
  }
  const a = path[lo];
  const b = path[Math.min(lo + 1, path.length - 1)];
  if (a[3] <= 0) return null;
  const span = Math.max(b[0] - a[0], 0.0001);
  const ratio = Math.max(0, Math.min(1, (time - a[0]) / span));
  return { x: a[1] + (b[1] - a[1]) * ratio, y: a[2] + (b[2] - a[2]) * ratio, hp: a[3] };
}

function projectilePos(item: ReplayUtility, time: number) {
  const path = item.path || [];
  if (!path.length) {
    const p = Math.max(0, Math.min(1, (time - item.t) / Math.max(0.01, item.land - item.t)));
    return { x: item.fromX + (item.x - item.fromX) * p, y: item.fromY + (item.y - item.fromY) * p };
  }
  let lo = 0;
  let hi = path.length - 1;
  while (lo < hi) {
    const mid = Math.ceil((lo + hi) / 2);
    if (path[mid][0] <= time) lo = mid;
    else hi = mid - 1;
  }
  const a = path[lo];
  const b = path[Math.min(lo + 1, path.length - 1)];
  const ratio = Math.max(0, Math.min(1, (time - a[0]) / Math.max(0.0001, b[0] - a[0])));
  return { x: a[1] + (b[1] - a[1]) * ratio, y: a[2] + (b[2] - a[2]) * ratio };
}

function drawSmokeVolume(ctx: CanvasRenderingContext2D, item: ReplayUtility, age: number) {
  const duration = item.end == null ? 20 : Math.max(0.2, item.end - item.land);
  if (age > duration) return;
  const grow = Math.min(1, Math.pow(age / 0.85, 0.65));
  const fade = age > duration - 2.0 ? Math.max(0, (duration - age) / 2.0) : 1;
  const baseSeed = item.x * 0.13 + item.y * 0.27;

  ctx.save();
  ctx.globalAlpha = fade * 0.82;
  // Soft layered puffs with radial shading for volumetric CS2 smoke look.
  for (let i = 0; i < 14; i++) {
    const angle = i * 2.39996 + hash01(baseSeed + i) * 0.35;
    const dist = (i === 0 ? 0 : 12 + hash01(baseSeed + i * 3) * 19) * grow;
    const wobbleX = Math.sin(age * 1.1 + i * 1.7) * 2.2;
    const wobbleY = Math.cos(age * 0.9 + i * 1.3) * 2.2;
    const px = item.x + Math.cos(angle) * dist + wobbleX;
    const py = item.y + Math.sin(angle) * dist + wobbleY;
    const pr = (18 + hash01(baseSeed + i * 7) * 10) * grow;
    const grad = ctx.createRadialGradient(px - pr * 0.2, py - pr * 0.2, pr * 0.1, px, py, pr);
    grad.addColorStop(0, '#dde4ec');
    grad.addColorStop(0.62, '#a7b2be');
    grad.addColorStop(1, 'rgba(120,130,142,0)');
    ctx.fillStyle = grad;
    ctx.beginPath();
    ctx.arc(px, py, pr, 0, Math.PI * 2);
    ctx.fill();
  }
  ctx.strokeStyle = 'rgba(230,236,242,0.5)';
  ctx.lineWidth = 2;
  ctx.beginPath();
  ctx.arc(item.x, item.y, 40 * grow, 0, Math.PI * 2);
  ctx.stroke();
  ctx.restore();
}

function drawSpreadingMolotov(ctx: CanvasRenderingContext2D, item: ReplayUtility, age: number) {
  const duration = item.end == null ? 7.0 : Math.max(0.3, item.end - item.land);
  if (age > duration + 0.6) return;
  const seed = item.x * 0.17 + item.y * 0.31 + item.t * 3.7;
  const extinguish = age > duration - 1.1 ? Math.max(0, (duration + 0.2 - age) / 1.3) : 1;

  ctx.save();
  // Stage 1: scorched ember floor spreads smoothly from center over ~1.4s.
  const floorSpread = Math.min(1, age / 1.35);
  const floorGrad = ctx.createRadialGradient(item.x, item.y, 4, item.x, item.y, 48 * floorSpread + 4);
  floorGrad.addColorStop(0, 'rgba(120, 28, 12, 0.7)');
  floorGrad.addColorStop(0.65, 'rgba(92, 22, 10, 0.42)');
  floorGrad.addColorStop(1, 'rgba(40, 12, 8, 0)');
  ctx.globalAlpha = extinguish;
  ctx.fillStyle = floorGrad;
  ctx.beginPath();
  ctx.arc(item.x, item.y, 48 * floorSpread + 4, 0, Math.PI * 2);
  ctx.fill();

  // Stage 2: 18 organic flame patches igniting sequentially outward (true creeping spread).
  for (let i = 0; i < 18; i++) {
    const rNorm = i < 4 ? 0.15 + hash01(seed + i * 2) * 0.2 : 0.35 + hash01(seed + i * 5) * 0.65;
    const igniteAt = rNorm * 1.3; // outer patches light up later as fire spreads
    if (age < igniteAt) continue;
    const localAge = age - igniteAt;
    const grow = Math.min(1, localAge / 0.38);
    const flicker = 0.86 + Math.sin(age * 11 + i * 2.1) * 0.14;
    const angle = (i / 18) * Math.PI * 2 + (hash01(seed + i * 11) - 0.5) * 0.55;
    const dist = rNorm * 40;
    const driftX = Math.sin(age * 4.5 + i) * 2.0;
    const driftY = Math.cos(age * 3.8 + i * 1.4) * 2.0;
    const fx = item.x + Math.cos(angle) * dist + driftX;
    const fy = item.y + Math.sin(angle) * dist + driftY;
    const rad = (11 + hash01(seed + i * 13) * 8) * grow * flicker;

    const grad = ctx.createRadialGradient(fx, fy, 1, fx, fy, rad);
    grad.addColorStop(0, 'rgba(255, 244, 178, 0.92)');
    grad.addColorStop(0.35, 'rgba(255, 140, 38, 0.88)');
    grad.addColorStop(0.72, 'rgba(218, 52, 24, 0.65)');
    grad.addColorStop(1, 'rgba(140, 20, 12, 0)');
    ctx.globalAlpha = extinguish * 0.9;
    ctx.fillStyle = grad;
    ctx.beginPath();
    ctx.arc(fx, fy, rad, 0, Math.PI * 2);
    ctx.fill();
  }

  // Stage 3: drifting glowing ember sparks while burning.
  if (age < duration) {
    ctx.globalAlpha = extinguish * 0.95;
    for (let s = 0; s < 10; s++) {
      const cycle = (age * 1.6 + hash01(seed + s * 19)) % 1;
      const a = hash01(seed + s * 23) * Math.PI * 2;
      const d = (6 + cycle * 44) * Math.min(1, age / 1.0);
      const ex = item.x + Math.cos(a) * d + Math.sin(age * 6 + s) * 3;
      const ey = item.y + Math.sin(a) * d - cycle * 14;
      ctx.fillStyle = s % 2 ? '#ffe999' : '#ff8c3a';
      ctx.globalAlpha = extinguish * (1 - cycle) * 0.9;
      ctx.beginPath();
      ctx.arc(ex, ey, 1.8 + (1 - cycle) * 1.6, 0, Math.PI * 2);
      ctx.fill();
    }
  }

  // Outer perimeter ring so boundaries stay readable at a glance.
  ctx.globalAlpha = extinguish * 0.55;
  ctx.strokeStyle = '#ff7b3e';
  ctx.lineWidth = 2;
  ctx.setLineDash([6, 4]);
  ctx.beginPath();
  ctx.arc(item.x, item.y, 41 * floorSpread, 0, Math.PI * 2);
  ctx.stroke();
  ctx.restore();
}

function drawHeExplosion(ctx: CanvasRenderingContext2D, item: ReplayUtility, age: number) {
  if (age > 1.35) return;
  const seed = item.x * 0.19 + item.y * 0.23;
  ctx.save();

  // Residual dark blast smoke (0.12s -> 1.35s)
  if (age > 0.08) {
    const smokeFade = Math.max(0, 1 - (age - 0.08) / 1.25);
    const smokeR = 24 + Math.min(age, 0.7) * 58;
    const sg = ctx.createRadialGradient(item.x, item.y, 4, item.x, item.y, smokeR);
    sg.addColorStop(0, 'rgba(65, 58, 52, 0.65)');
    sg.addColorStop(0.65, 'rgba(42, 38, 35, 0.35)');
    sg.addColorStop(1, 'rgba(20, 18, 16, 0)');
    ctx.globalAlpha = smokeFade;
    ctx.fillStyle = sg;
    ctx.beginPath();
    ctx.arc(item.x, item.y, smokeR, 0, Math.PI * 2);
    ctx.fill();
  }

  // Primary fiery blast core + jagged flame spikes (0 -> 0.42s)
  if (age < 0.42) {
    const p = age / 0.42;
    const coreR = 14 + Math.sin(p * Math.PI * 0.65) * 42;
    const fg = ctx.createRadialGradient(item.x, item.y, 0, item.x, item.y, coreR);
    fg.addColorStop(0, 'rgba(255, 252, 224, 1)');
    fg.addColorStop(0.32, 'rgba(255, 198, 72, 0.95)');
    fg.addColorStop(0.68, 'rgba(232, 78, 32, 0.78)');
    fg.addColorStop(1, 'rgba(140, 24, 14, 0)');
    ctx.globalAlpha = 1 - p * 0.85;
    ctx.fillStyle = fg;
    ctx.beginPath();
    ctx.arc(item.x, item.y, coreR, 0, Math.PI * 2);
    ctx.fill();

    // Flame spikes radiating outward
    ctx.globalAlpha = (1 - p) * 0.9;
    ctx.strokeStyle = '#ffbf5e';
    ctx.lineWidth = 4 * (1 - p * 0.5);
    for (let i = 0; i < 10; i++) {
      const a = (i / 10) * Math.PI * 2 + hash01(seed + i) * 0.3;
      const len = coreR * (1.1 + hash01(seed + i * 7) * 0.55);
      ctx.beginPath();
      ctx.moveTo(item.x + Math.cos(a) * (coreR * 0.25), item.y + Math.sin(a) * (coreR * 0.25));
      ctx.lineTo(item.x + Math.cos(a) * len, item.y + Math.sin(a) * len);
      ctx.stroke();
    }
  }

  // Dual shockwave rings (0 -> 0.65s)
  if (age < 0.65) {
    const sw = age / 0.65;
    ctx.globalAlpha = (1 - sw) * 0.85;
    ctx.strokeStyle = '#ffe1a6';
    ctx.lineWidth = 4 * (1 - sw);
    ctx.beginPath();
    ctx.arc(item.x, item.y, 12 + sw * 92, 0, Math.PI * 2);
    ctx.stroke();

    ctx.globalAlpha = (1 - sw) * 0.45;
    ctx.strokeStyle = '#ff8b4a';
    ctx.lineWidth = 2.5;
    ctx.beginPath();
    ctx.arc(item.x, item.y, 6 + sw * 68, 0, Math.PI * 2);
    ctx.stroke();
  }

  // Shrapnel sparks
  if (age < 0.55) {
    const sp = age / 0.55;
    ctx.globalAlpha = 1 - sp;
    for (let i = 0; i < 14; i++) {
      const a = hash01(seed + i * 17) * Math.PI * 2;
      const dist = 10 + sp * (45 + hash01(seed + i * 29) * 58);
      ctx.fillStyle = i % 2 ? '#fff0b3' : '#ff7b3e';
      ctx.beginPath();
      ctx.arc(item.x + Math.cos(a) * dist, item.y + Math.sin(a) * dist, 2.6 * (1 - sp * 0.5), 0, Math.PI * 2);
      ctx.fill();
    }
  }
  ctx.restore();
}

function drawFlashBurst(ctx: CanvasRenderingContext2D, item: ReplayUtility, age: number) {
  if (age > 0.78) return;
  const p = age / 0.78;
  ctx.save();
  const fg = ctx.createRadialGradient(item.x, item.y, 0, item.x, item.y, 26 + p * 36);
  fg.addColorStop(0, 'rgba(255, 255, 240, 0.98)');
  fg.addColorStop(0.5, 'rgba(255, 240, 155, 0.55)');
  fg.addColorStop(1, 'rgba(255, 240, 155, 0)');
  ctx.globalAlpha = 1 - p;
  ctx.fillStyle = fg;
  ctx.beginPath();
  ctx.arc(item.x, item.y, 26 + p * 36, 0, Math.PI * 2);
  ctx.fill();

  ctx.strokeStyle = '#fff9c4';
  ctx.lineWidth = 4 * (1 - p * 0.6);
  for (let i = 0; i < 8; i++) {
    const a = (i * Math.PI) / 4;
    ctx.beginPath();
    ctx.moveTo(item.x + Math.cos(a) * 14, item.y + Math.sin(a) * 14);
    ctx.lineTo(item.x + Math.cos(a) * (20 + p * 68), item.y + Math.sin(a) * (20 + p * 68));
    ctx.stroke();
  }
  ctx.restore();
}

function drawTrail(ctx: CanvasRenderingContext2D, player: ReplayPlayer, time: number) {
  const start = Math.max(0, time - 4.5);
  const pts = player.path.filter((p) => p[0] >= start && p[0] <= time && p[3] > 0);
  if (pts.length < 2) return;
  ctx.beginPath();
  ctx.moveTo(pts[0][1], pts[0][2]);
  for (let i = 1; i < pts.length; i++) ctx.lineTo(pts[i][1], pts[i][2]);
  ctx.strokeStyle = player.side === 'T' ? 'rgba(232,155,76,0.52)' : 'rgba(94,166,232,0.52)';
  ctx.lineWidth = 3.5;
  ctx.stroke();
}

export default function RadarCanvas({
  replay,
  time,
  lang,
  showTrails,
  showKills,
  showUtility,
  showNames,
}: Props) {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const smokeCanvasRef = useRef<HTMLCanvasElement | null>(null);
  const radarImgRef = useRef<HTMLImageElement | null>(null);
  const [radarReady, setRadarReady] = useState(0);

  useEffect(() => {
    const img = new Image();
    img.onload = () => {
      radarImgRef.current = img;
      setRadarReady((v) => v + 1);
    };
    img.src = radarUrl(replay.map);
    if (img.complete && img.naturalWidth) {
      radarImgRef.current = img;
      setRadarReady((v) => v + 1);
    }
  }, [replay.map]);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    if (!smokeCanvasRef.current) {
      smokeCanvasRef.current = document.createElement('canvas');
      smokeCanvasRef.current.width = 1024;
      smokeCanvasRef.current.height = 1024;
    }
    const smokeCtx = smokeCanvasRef.current.getContext('2d')!;

    ctx.clearRect(0, 0, 1024, 1024);
    ctx.fillStyle = '#201f1c';
    ctx.fillRect(0, 0, 1024, 1024);

    if (radarImgRef.current && radarImgRef.current.complete && radarImgRef.current.naturalWidth) {
      ctx.drawImage(radarImgRef.current, 0, 0, 1024, 1024);
    }

    if (showTrails) {
      for (const p of replay.players) drawTrail(ctx, p, time);
    }

    if (showUtility) {
      // Draw molotovs first underneath smoke volumes.
      for (const u of replay.utilities) {
        if (u.type === 'molotov' && time >= u.land) {
          drawSpreadingMolotov(ctx, u, time - u.land);
        }
      }

      // Draw volumetric smoke layer and punch real temporary holes on HE detonation.
      smokeCtx.clearRect(0, 0, 1024, 1024);
      for (const u of replay.utilities) {
        if (u.type === 'smoke' && time >= u.land) drawSmokeVolume(smokeCtx, u, time - u.land);
      }
      for (const g of replay.utilities) {
        if (g.type !== 'he') continue;
        const age = time - g.land;
        if (age < 0 || age > 2.65) continue;
        const openness =
          age < 0.16 ? 1 - Math.pow(1 - age / 0.16, 3) : age < 1.95 ? 1 : 1 - Math.pow((age - 1.95) / 0.7, 2);
        const radius = Math.max(1, 56 * Math.max(0, openness));
        smokeCtx.save();
        smokeCtx.globalCompositeOperation = 'destination-out';
        const hole = smokeCtx.createRadialGradient(g.x, g.y, 0, g.x, g.y, radius);
        hole.addColorStop(0, 'rgba(0,0,0,1)');
        hole.addColorStop(0.68, 'rgba(0,0,0,0.94)');
        hole.addColorStop(1, 'rgba(0,0,0,0)');
        smokeCtx.fillStyle = hole;
        smokeCtx.beginPath();
        smokeCtx.arc(g.x, g.y, radius, 0, Math.PI * 2);
        smokeCtx.fill();
        smokeCtx.restore();
      }
      ctx.drawImage(smokeCanvasRef.current, 0, 0);

      // Projectiles in flight + HE explosions + flash bursts + decoys.
      for (const u of replay.utilities) {
        if (time < u.t) continue;
        if (time < u.land) {
          const pt = projectilePos(u, time);
          const prev = projectilePos(u, Math.max(u.t, time - 0.18));
          const c = COLORS[u.type as keyof typeof COLORS] ?? '#dfe6ed';
          ctx.save();
          ctx.globalAlpha = 0.75;
          ctx.strokeStyle = c;
          ctx.lineWidth = 3;
          ctx.setLineDash([5, 4]);
          ctx.beginPath();
          ctx.moveTo(prev.x, prev.y);
          ctx.lineTo(pt.x, pt.y);
          ctx.stroke();
          ctx.setLineDash([]);
          ctx.beginPath();
          ctx.arc(pt.x, pt.y, 7.5, 0, Math.PI * 2);
          ctx.fillStyle = c;
          ctx.fill();
          ctx.strokeStyle = '#181614';
          ctx.lineWidth = 2.5;
          ctx.stroke();
          ctx.restore();
        } else if (u.type === 'he') {
          drawHeExplosion(ctx, u, time - u.land);
        } else if (u.type === 'flash') {
          drawFlashBurst(ctx, u, time - u.land);
        } else if (u.type === 'decoy') {
          const age = time - u.land;
          if (age <= 15) {
            ctx.save();
            ctx.globalAlpha = 0.65 * (1 - age / 15);
            ctx.strokeStyle = COLORS.decoy;
            ctx.lineWidth = 3;
            ctx.beginPath();
            ctx.arc(u.x, u.y, 14 + (age % 1) * 20, 0, Math.PI * 2);
            ctx.stroke();
            ctx.restore();
          }
        }
      }
    }

    if (showKills) {
      for (const k of replay.kills) {
        if (k.t > time) continue;
        const size = k.first ? 14 : 11;
        ctx.beginPath();
        ctx.moveTo(k.x - size, k.y - size);
        ctx.lineTo(k.x + size, k.y + size);
        ctx.moveTo(k.x + size, k.y - size);
        ctx.lineTo(k.x - size, k.y + size);
        ctx.strokeStyle = '#181614';
        ctx.lineWidth = 8;
        ctx.stroke();
        ctx.strokeStyle = COLORS.kill;
        ctx.lineWidth = 4.5;
        ctx.stroke();
      }
    }

    const activePlayers: { name: string; side: 'T' | 'CT'; x: number; y: number; hp: number }[] = [];
    for (const p of replay.players) {
      const pt = samplePlayerPath(p.path, time);
      if (!pt) continue;
      activePlayers.push({ name: p.name, side: p.side, x: pt.x, y: pt.y, hp: pt.hp });
      // Base circle
      ctx.beginPath();
      ctx.arc(pt.x, pt.y, 12.5, 0, Math.PI * 2);
      ctx.fillStyle = COLORS[p.side];
      ctx.fill();
      ctx.strokeStyle = '#181614';
      ctx.lineWidth = 3;
      ctx.stroke();

      // HLTV-style radial HP arc around every player dot
      const hpRatio = Math.max(0, Math.min(1, pt.hp / 100));
      ctx.beginPath();
      ctx.arc(pt.x, pt.y, 16, 0, Math.PI * 2);
      ctx.strokeStyle = 'rgba(20, 18, 16, 0.72)';
      ctx.lineWidth = 3.5;
      ctx.stroke();
      ctx.beginPath();
      ctx.arc(pt.x, pt.y, 16, -Math.PI / 2, -Math.PI / 2 + Math.PI * 2 * hpRatio);
      ctx.strokeStyle = pt.hp <= 35 ? '#ff5552' : pt.hp <= 65 ? '#f5c249' : p.side === 'T' ? '#ffcf8f' : '#a8d6ff';
      ctx.lineWidth = 3.2;
      ctx.stroke();
    }

    if (showNames && activePlayers.length) {
      ctx.font = '700 17px Inter, PingFang SC, Microsoft YaHei, sans-serif';
      ctx.textAlign = 'center';
      const placed: { x: number; y: number; w: number }[] = [];
      const ordered = [...activePlayers].sort((a, b) => a.y - b.y || a.x - b.x);
      for (const item of ordered) {
        const displayLabel = item.hp < 100 ? `${item.name} ${item.hp}` : item.name;
        const w = ctx.measureText(displayLabel).width + 12;
        const h = 26;
        let lx = Math.max(w / 2 + 4, Math.min(1024 - w / 2 - 4, item.x));
        let ly = item.y - 24;
        const offsets = [
          [0, 0], [0, -h], [0, h + 24], [-w * 0.45, -h * 0.6], [w * 0.45, -h * 0.6],
          [0, -2 * h], [0, 2 * h + 18], [-w * 0.62, 0], [w * 0.62, 0],
        ];
        for (const [dx, dy] of offsets) {
          const tx = Math.max(w / 2 + 4, Math.min(1024 - w / 2 - 4, item.x + dx));
          const ty = Math.max(20, Math.min(1012, item.y - 24 + dy));
          const collides = placed.some(
            (b) => Math.abs(tx - b.x) < (w + b.w) * 0.5 && Math.abs(ty - b.y) < h
          );
          if (!collides) {
            lx = tx;
            ly = ty;
            break;
          }
        }
        placed.push({ x: lx, y: ly, w });
        ctx.lineWidth = 4.5;
        ctx.strokeStyle = '#181614';
        ctx.strokeText(displayLabel, lx, ly);
        ctx.fillStyle = item.hp <= 35 ? '#ffb4b2' : '#fffdf8';
        ctx.fillText(displayLabel, lx, ly);
      }
    }
  }, [replay, time, showTrails, showKills, showUtility, showNames, radarReady]);

  const recentKills = showKills ? replay.kills.filter((k) => k.t <= time && time - k.t <= 6.5).slice(-4) : [];
  const sideMap = Object.fromEntries(replay.players.map((p) => [p.name, p.side]));

  return (
    <div className="relative mx-auto aspect-square w-full max-w-[600px] overflow-hidden rounded-lg border-2 border-[#2e2b26] bg-[var(--radar-frame)] shadow-md">
      <canvas ref={canvasRef} width={1024} height={1024} className="block h-full w-full" />
      {recentKills.length > 0 ? (
        <div className="pointer-events-none absolute right-2.5 top-2.5 flex max-w-[68%] flex-col items-end gap-1.5">
          {recentKills.map((k, idx) => (
            <div
              key={`${k.t}-${k.victim}-${idx}`}
              className="truncate rounded-md border border-white/15 border-l-3 border-l-[#e05753] bg-[#1a1815]/92 px-2.5 py-1 text-xs text-[#faf6ef] shadow-sm"
            >
              <span className={sideMap[k.attacker] === 'T' ? 'font-bold text-[#f2aa5c]' : 'font-bold text-[#78b7f0]'}>
                {k.attacker}
              </span>{' '}
              <span className="text-[#cfc6b8]">[{lang === 'en' ? k.weapon_en : k.weapon_zh}]</span>{' '}
              <span className={sideMap[k.victim] === 'T' ? 'font-bold text-[#f2aa5c]' : 'font-bold text-[#78b7f0]'}>
                {k.victim}
              </span>
            </div>
          ))}
        </div>
      ) : null}
    </div>
  );
}
