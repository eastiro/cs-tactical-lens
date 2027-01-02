import { useEffect, useMemo, useRef, useState } from 'react';
import { Play, X } from 'lucide-react';
import { fetchPlaybook, radarUrl } from '../api';
import { ECONOMY_ORDER, UI_TEXT, econLabel, fmtSec, formatSetup, zoneLabel } from '../i18n';
import type { EconomyKey, Lang, MetaResponse, OpeningDot, OpeningZone, PlaybookResponse, Side } from '../types';

interface Props {
  meta: MetaResponse;
  lang: Lang;
  initialMap?: string;
  initialTeam?: string;
  initialSide?: Side;
  onOpenReplay: (matchKey: string, round: number, second?: number) => void;
}

const COLOR_A = '#c46d27'; // warm terracotta amber
const COLOR_B = '#2e6796'; // slate steel blue

export default function OpeningPlaybook({
  meta,
  lang,
  initialMap,
  initialTeam,
  initialSide,
  onOpenReplay,
}: Props) {
  const t = UI_TEXT[lang];
  const [mapName, setMapName] = useState(
    initialMap && meta.maps.some((m) => m.id === initialMap)
      ? initialMap
      : meta.maps.some((m) => m.id === 'de_mirage')
        ? 'de_mirage'
        : meta.maps[0]?.id ?? 'de_mirage'
  );
  const [team, setTeam] = useState(initialTeam || 'Falcons');
  const [compareTeam, setCompareTeam] = useState('');
  const [side, setSide] = useState<Side>(initialSide || 'T');
  const [economy, setEconomy] = useState<EconomyKey>('all');
  const [data, setData] = useState<PlaybookResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [selectedFormation, setSelectedFormation] = useState<string | null>(null);
  const [selectedZone, setSelectedZone] = useState<string | null>(null);
  const [showAllSetups, setShowAllSetups] = useState(false);

  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const radarImgRef = useRef<HTMLImageElement | null>(null);
  const zoneHitRef = useRef<{ zone: string; x: number; y: number; r: number }[]>([]);

  // Update when parent jumps from TeamMatrix.
  useEffect(() => {
    if (initialMap && initialMap !== mapName) setMapName(initialMap);
    if (initialTeam && initialTeam !== team) setTeam(initialTeam);
    if (initialSide && initialSide !== side) setSide(initialSide);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [initialMap, initialTeam, initialSide]);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError('');
    setSelectedFormation(null);
    setSelectedZone(null);
    setShowAllSetups(false);
    fetchPlaybook({ map: mapName, team, side, economy, compare: compareTeam || undefined })
      .then((res) => {
        if (cancelled) return;
        setData(res);
      })
      .catch((err) => {
        if (cancelled) return;
        // Fallback to first available team on this map if the previous team has no data on it.
        setError(String(err));
        setData(null);
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [mapName, team, side, economy, compareTeam]);

  // Keep URL in sync when user changes map/team/side/compare.
  useEffect(() => {
    const q = new URLSearchParams({ tab: 'playbook', map: mapName, team, side, lang });
    if (economy !== 'all') q.set('economy', economy);
    if (compareTeam) q.set('compare', compareTeam);
    window.history.replaceState(null, '', `?${q.toString()}`);
  }, [mapName, team, side, economy, compareTeam, lang]);

  // If the user switches map and current team doesn't exist on it, auto-pick the top team.
  useEffect(() => {
    if (error && meta.teams.length > 0) {
      fetchPlaybook({ map: mapName, team: 'Falcons', side, economy })
        .then((res) => {
          const fallback = res.available_teams[0]?.team;
          if (fallback && fallback !== team) {
            setTeam(fallback);
            setCompareTeam('');
          }
        })
        .catch(() => {});
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [mapName, error]);

  // Load radar image whenever map changes.
  useEffect(() => {
    const img = new Image();
    img.src = radarUrl(mapName);
    img.onload = () => {
      radarImgRef.current = img;
      drawRadar();
    };
    radarImgRef.current = img.complete ? img : null;
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [mapName]);

  const filteredRounds = useMemo(() => {
    if (!data) return [];
    let list = data.primary.rounds;
    if (selectedFormation) {
      list = list.filter((r) => r.formation === selectedFormation);
    }
    if (selectedZone) {
      list = list.filter((r) => r.dominant_zone === selectedZone);
    }
    return list;
  }, [data, selectedFormation, selectedZone]);

  const drawDots = (ctx: CanvasRenderingContext2D, dots: OpeningDot[], color: string, dimNonMatch: boolean) => {
    for (const d of dots) {
      const matchForm = !selectedFormation || d.formation === selectedFormation;
      const matchZone = !selectedZone || d.zone === selectedZone;
      const active = matchForm && matchZone;
      if (!active && dimNonMatch) {
        ctx.globalAlpha = 0.08;
      } else {
        ctx.globalAlpha = 0.58;
      }
      ctx.beginPath();
      ctx.arc(d.x, d.y, active ? 7.5 : 5, 0, Math.PI * 2);
      ctx.fillStyle = color;
      ctx.fill();
    }
    ctx.globalAlpha = 1;
  };

  const drawZoneBubbles = (
    ctx: CanvasRenderingContext2D,
    zones: OpeningZone[],
    color: string,
    clickable: boolean,
    placedBoxes: { x: number; y: number; w: number; h: number }[],
    offsetY = 0
  ) => {
    if (clickable) zoneHitRef.current = [];
    ctx.font = '600 21px Inter, PingFang SC, Microsoft YaHei, sans-serif';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    for (const z of zones) {
      const isSelected = clickable && selectedZone === z.zone;
      const r = 24 + z.share * 32;
      const label = `${zoneLabel(z.zone, lang)} ${Math.round(z.share * 100)}%`;
      const tw = ctx.measureText(label).width + 26;
      const th = 32;
      const cx = Math.max(tw / 2 + 8, Math.min(1016 - tw / 2, z.x));
      let cy = Math.max(24, Math.min(1000, z.y + offsetY));

      // Collision avoidance so dual-team zone pills never overlap each other.
      const tries = [0, 38, -38, 76, -76];
      for (const dy of tries) {
        const ty = Math.max(24, Math.min(1000, z.y + offsetY + dy));
        const collides = placedBoxes.some(
          (b) => Math.abs(cx - b.x) < (tw + b.w) * 0.52 && Math.abs(ty - b.y) < (th + b.h) * 0.55
        );
        if (!collides) {
          cy = ty;
          break;
        }
      }
      placedBoxes.push({ x: cx, y: cy, w: tw, h: th });

      ctx.beginPath();
      ctx.arc(z.x, z.y, r + 8, 0, Math.PI * 2);
      ctx.fillStyle = color;
      ctx.globalAlpha = isSelected ? 0.25 : 0.11;
      ctx.fill();
      ctx.globalAlpha = 1;

      ctx.fillStyle = isSelected ? color : 'rgba(255,253,248,0.95)';
      ctx.strokeStyle = isSelected ? '#1f1c18' : color;
      ctx.lineWidth = isSelected ? 3 : 2.5;
      ctx.beginPath();
      ctx.roundRect(cx - tw / 2, cy - th / 2, tw, th, 8);
      ctx.fill();
      ctx.stroke();

      ctx.fillStyle = isSelected ? '#fffdf8' : '#1f1c18';
      ctx.fillText(label, cx, cy + 1);

      if (clickable) {
        zoneHitRef.current.push({ zone: z.zone, x: cx, y: cy, r: Math.max(r, tw / 2) });
      }
    }
  };

  const drawRadar = () => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    ctx.clearRect(0, 0, 1024, 1024);
    ctx.fillStyle = '#16181c';
    ctx.fillRect(0, 0, 1024, 1024);

    if (radarImgRef.current && radarImgRef.current.complete && radarImgRef.current.naturalWidth) {
      ctx.globalAlpha = 0.88;
      ctx.drawImage(radarImgRef.current, 0, 0, 1024, 1024);
      ctx.globalAlpha = 1;
    }

    if (!data) return;
    const hasFilter = Boolean(selectedFormation || selectedZone);
    if (data.compare) {
      drawDots(ctx, data.compare.dots, COLOR_B, false);
    }
    drawDots(ctx, data.primary.dots, COLOR_A, hasFilter);
    const placedBoxes: { x: number; y: number; w: number; h: number }[] = [];
    drawZoneBubbles(ctx, data.primary.zones, COLOR_A, true, placedBoxes, data.compare ? -20 : 0);
    if (data.compare) {
      drawZoneBubbles(ctx, data.compare.zones, COLOR_B, false, placedBoxes, 22);
    }
  };

  useEffect(() => {
    drawRadar();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [data, selectedFormation, selectedZone, lang]);

  const handleCanvasClick = (e: React.MouseEvent<HTMLCanvasElement>) => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const rect = canvas.getBoundingClientRect();
    const x = ((e.clientX - rect.left) / rect.width) * 1024;
    const y = ((e.clientY - rect.top) / rect.height) * 1024;
    let hit: string | null = null;
    for (const item of zoneHitRef.current) {
      if (Math.hypot(x - item.x, y - item.y) <= item.r) {
        hit = item.zone;
        break;
      }
    }
    if (hit) {
      setSelectedZone((prev) => (prev === hit ? null : hit));
      setSelectedFormation(null);
    } else if (selectedZone || selectedFormation) {
      setSelectedZone(null);
      setSelectedFormation(null);
    }
  };

  const teamOptions = data?.available_teams ?? meta.teams.map((name) => ({ team: name, matches: 0, samples: 0 }));
  const setups = data?.primary.setups ?? [];
  const visibleSetups = showAllSetups ? setups : setups.slice(0, 5);
  const extraCount = Math.max(0, setups.length - 5);
  const econCounts = data?.primary.economy_counts ?? {};

  return (
    <div className="space-y-3">
      {/* Minimal single-row control bar: 4 core controls only */}
      <div className="flex flex-wrap items-center gap-2.5 rounded-lg border border-[var(--border)] bg-[var(--surface)] px-4 py-2.5 shadow-sm">
        <label className="flex items-center gap-1.5 text-sm text-[var(--muted)]">
          <span>{t.map}</span>
          <select
            aria-label={t.map}
            value={mapName}
            onChange={(e) => setMapName(e.target.value)}
            className="h-9 px-2.5"
          >
            {meta.maps.map((m) => (
              <option key={m.id} value={m.id}>
                {m.label}
              </option>
            ))}
          </select>
        </label>

        <label className="flex items-center gap-1.5 text-sm text-[var(--muted)]">
          <span>{t.team}</span>
          <select
            aria-label={t.team}
            value={team}
            onChange={(e) => {
              setTeam(e.target.value);
              if (e.target.value === compareTeam) setCompareTeam('');
            }}
            className="h-9 px-2.5"
          >
            {teamOptions.map((item) => (
              <option key={item.team} value={item.team}>
                {item.team}
                {item.matches ? ` (${item.matches}${t.matchesUnit}${item.matches < 3 ? ` · ${t.fewSamples}` : ''})` : ''}
              </option>
            ))}
          </select>
        </label>

        <div className="flex overflow-hidden rounded-md border border-[var(--border-strong)] bg-[var(--surface-2)]">
          {(['T', 'CT'] as Side[]).map((s) => (
            <button
              key={s}
              type="button"
              onClick={() => setSide(s)}
              className={`h-9 px-3.5 text-sm font-semibold transition-colors ${
                side === s
                  ? s === 'T'
                    ? 'bg-[var(--t)] text-white'
                    : 'bg-[var(--ct)] text-white'
                  : 'text-[var(--muted)] hover:text-[var(--text)]'
              }`}
            >
              {s}
            </button>
          ))}
        </div>

        <label className="flex items-center gap-1.5 text-sm text-[var(--muted)]">
          <span>{t.compare}</span>
          <select
            aria-label={t.compare}
            value={compareTeam}
            onChange={(e) => setCompareTeam(e.target.value)}
            className="h-9 px-2.5"
          >
            <option value="">{t.noCompare}</option>
            {teamOptions
              .filter((item) => item.team !== team)
              .map((item) => (
                <option key={item.team} value={item.team}>
                  {item.team}
                  {item.matches ? ` (${item.matches}${t.matchesUnit})` : ''}
                </option>
              ))}
          </select>
        </label>

        {/* Economy pills with real sample counts */}
        <div className="ml-auto flex flex-wrap items-center gap-1.5">
          {ECONOMY_ORDER.map((key) => {
            const n = econCounts[key];
            const active = economy === key;
            return (
              <button
                key={key}
                type="button"
                onClick={() => setEconomy(key)}
                className={`h-8 rounded-md border px-2.5 text-xs tabular transition-colors ${
                  active
                    ? 'border-[var(--accent)] bg-[var(--accent-soft)] font-semibold text-[var(--accent)]'
                    : n === 0
                      ? 'border-transparent text-[var(--dim)] opacity-55 hover:opacity-80'
                      : 'border-[var(--border)] bg-[var(--surface-2)] text-[var(--muted)] hover:text-[var(--text)]'
                }`}
              >
                {econLabel(key, lang)}
                {typeof n === 'number' ? <span className="ml-1 mono text-[11px] opacity-80">{n}</span> : null}
              </button>
            );
          })}
        </div>
      </div>

      {/* Main split: Radar dominates left, concise Top 5 setups + clickable rounds on right */}
      <div className="grid grid-cols-1 gap-3 md:grid-cols-[minmax(0,1.25fr)_minmax(320px,0.75fr)]">
        {/* Left: Interactive Radar */}
        <div className="rounded-lg border border-[var(--border)] bg-[var(--surface)] p-4 shadow-sm">
          <div className="mb-2.5 flex flex-wrap items-center justify-between gap-2 text-sm">
            <div className="flex items-center gap-3">
              <span className="flex items-center gap-1.5 font-semibold text-[var(--text)]">
                <span className="inline-block h-2.5 w-2.5 rounded-full" style={{ background: COLOR_A }} />
                {data?.primary.team ?? team}
                {data ? (
                  <span className="mono font-normal text-[var(--muted)]">
                    {data.primary.match_count}
                    {t.matchesUnit} · {data.primary.filtered_rounds}
                    {t.roundsUnit}
                  </span>
                ) : null}
              </span>
              {data?.compare ? (
                <span className="flex items-center gap-1.5 font-semibold text-[var(--text)]">
                  <span className="inline-block h-2.5 w-2.5 rounded-full" style={{ background: COLOR_B }} />
                  {data.compare.team}
                  <span className="mono font-normal text-[var(--muted)]">
                    {data.compare.match_count}
                    {t.matchesUnit} · {data.compare.filtered_rounds}
                    {t.roundsUnit}
                  </span>
                </span>
              ) : null}
            </div>
            <div className="flex items-center gap-2 text-[var(--muted)] tabular">
              {data?.primary.median_contact != null ? (
                <span>
                  {t.medianContact}{' '}
                  <strong className="mono text-[var(--text)]">{fmtSec(data.primary.median_contact)}</strong>
                </span>
              ) : null}
              {(selectedZone || selectedFormation) ? (
                <button
                  type="button"
                  onClick={() => {
                    setSelectedZone(null);
                    setSelectedFormation(null);
                  }}
                  className="inline-flex items-center gap-1 rounded border border-[var(--border-strong)] px-2 py-0.5 text-[11px] text-[var(--text)] hover:bg-[var(--surface-3)]"
                >
                  <X size={11} />
                  {t.clearFilter}
                </button>
              ) : null}
            </div>
          </div>

          <div className="relative mx-auto aspect-square w-full max-w-[700px] overflow-hidden rounded border border-[var(--border)] bg-[#16181c]">
            <canvas
              ref={canvasRef}
              width={1024}
              height={1024}
              onClick={handleCanvasClick}
              className="h-full w-full cursor-pointer"
            />
            {loading ? (
              <div className="absolute inset-0 flex items-center justify-center bg-black/45 text-xs text-[var(--text)]">
                {t.loading}
              </div>
            ) : null}
          </div>

          <p className="mt-2 text-[11px] text-[var(--dim)]">
            {data?.compare
              ? t.hintDoubleLayer.replace('{a}', data.primary.team).replace('{b}', data.compare.team)
              : t.hintClickZone}
          </p>
        </div>

        {/* Right: Top 5 setups + matching clickable rounds */}
        <div className="flex flex-col gap-3">
          {/* Top 5 openings */}
          <div className="rounded-md border border-[var(--border)] bg-[var(--surface)] p-3">
            <div className="mb-2 flex items-center justify-between">
              <h2 className="text-sm font-semibold text-[var(--text)]">{t.topSetups}</h2>
              <span className="mono text-[11px] text-[var(--muted)] tabular">
                {data?.primary.filtered_rounds ?? 0} {t.roundsUnit}
              </span>
            </div>

            {setups.length === 0 ? (
              <p className="py-4 text-center text-xs text-[var(--muted)]">{loading ? t.loading : t.noRounds}</p>
            ) : (
              <div className="space-y-1.5">
                {visibleSetups.map((s) => {
                  const active = selectedFormation === s.formation;
                  const humanLabel = formatSetup(s.a, s.b, s.mid, s.spawn, lang);
                  const cmpMatch = data?.compare?.setups.find((c) => c.formation === s.formation);
                  return (
                    <button
                      key={s.formation}
                      type="button"
                      onClick={() => {
                        setSelectedFormation((prev) => (prev === s.formation ? null : s.formation));
                        setSelectedZone(null);
                      }}
                      className={`w-full rounded border px-2.5 py-2 text-left transition-colors ${
                        active
                          ? 'border-[var(--accent)] bg-[var(--surface-3)]'
                          : 'border-[var(--border)] bg-[var(--bg-raise)] hover:border-[var(--border-strong)]'
                      }`}
                    >
                      <div className="flex items-center justify-between gap-2 text-xs">
                        <span className="font-semibold text-[var(--text)]">{humanLabel}</span>
                        <span className="mono tabular text-[var(--muted)]">
                          <strong className="text-[var(--text)]">{Math.round(s.share * 100)}%</strong> ({s.count}/{s.matches}
                          {t.matchesUnit})
                          {data?.compare ? (
                            <span className="ml-1.5 text-[var(--ct)]">
                              vs {cmpMatch ? `${Math.round(cmpMatch.share * 100)}%` : '0%'}
                            </span>
                          ) : null}
                        </span>
                      </div>
                      <div className="mt-1.5 flex h-1.5 w-full overflow-hidden rounded-full bg-[var(--surface-3)]">
                        <div style={{ width: `${Math.min(100, s.share * 100)}%`, background: COLOR_A }} />
                      </div>
                      {data?.compare ? (
                        <div className="mt-1 flex h-1 w-full overflow-hidden rounded-full bg-[var(--surface-3)]">
                          <div
                            style={{
                              width: `${Math.min(100, (cmpMatch?.share ?? 0) * 100)}%`,
                              background: COLOR_B,
                            }}
                          />
                        </div>
                      ) : null}
                    </button>
                  );
                })}
                {extraCount > 0 ? (
                  <button
                    type="button"
                    onClick={() => setShowAllSetups((prev) => !prev)}
                    className="w-full rounded border border-dashed border-[var(--border)] py-1.5 text-[11px] text-[var(--muted)] hover:border-[var(--border-strong)] hover:text-[var(--text)]"
                  >
                    {showAllSetups
                      ? t.collapseSetups
                      : t.showMoreSetups.replace('{n}', String(extraCount))}
                  </button>
                ) : null}
              </div>
            )}
          </div>

          {/* Clickable matching rounds -> opens MatchReplay directly */}
          <div className="flex min-h-0 flex-1 flex-col rounded-md border border-[var(--border)] bg-[var(--surface)] p-3">
            <div className="mb-2 flex items-center justify-between gap-2">
              <h2 className="text-sm font-semibold text-[var(--text)]">
                {t.matchingRounds}
                {selectedZone ? (
                  <span className="ml-1.5 text-xs font-normal text-[var(--accent)]">
                    · {zoneLabel(selectedZone, lang)}
                  </span>
                ) : null}
              </h2>
              <span className="mono text-[11px] text-[var(--muted)] tabular">{filteredRounds.length}</span>
            </div>

            {filteredRounds.length === 0 ? (
              <p className="py-6 text-center text-xs text-[var(--muted)]">{loading ? t.loading : t.noRounds}</p>
            ) : (
              <div className="max-h-[420px] space-y-1 overflow-y-auto pr-1">
                {filteredRounds.map((r) => (
                  <div
                    key={`${r.match_key}-${r.round}`}
                    className="flex items-center justify-between gap-2 rounded border border-[var(--border)] bg-[var(--bg-raise)] px-2.5 py-1.5 hover:border-[var(--border-strong)]"
                  >
                    <div className="min-w-0">
                      <div className="truncate text-xs font-medium text-[var(--text)]">
                        vs {r.opponent} · <span className="mono">R{String(r.round).padStart(2, '0')}</span> ·{' '}
                        <span className="text-[var(--muted)]">{formatSetup(r.a, r.b, r.mid, r.spawn, lang)}</span>
                      </div>
                      <div className="mono truncate text-[11px] text-[var(--dim)] tabular">
                        {econLabel(r.economy, lang)} · {t.firstContact} {fmtSec(r.contact_second)}
                      </div>
                    </div>
                    {r.playable ? (
                      <button
                        type="button"
                        onClick={() => onOpenReplay(r.match_key, r.round, Math.max(0, (r.contact_second ?? 5) - 5))}
                        className="inline-flex h-8 shrink-0 items-center gap-1 rounded-md border border-[var(--accent)] bg-[var(--accent-soft)] px-2.5 text-xs font-semibold text-[var(--accent)] hover:bg-[var(--accent)] hover:text-white"
                      >
                        <Play size={11} fill="currentColor" />
                        {t.watchReplay}
                      </button>
                    ) : null}
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
