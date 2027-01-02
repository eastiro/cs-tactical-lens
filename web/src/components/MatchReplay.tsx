import { useEffect, useMemo, useRef, useState } from 'react';
import { ChevronLeft, ChevronRight, ListFilter, Pause, Play, Search, X } from 'lucide-react';
import { fetchMatchSummary, fetchMatches, fetchRoundReplay } from '../api';
import { UI_TEXT, econLabel, fmtClock, fmtSec, utilLabel } from '../i18n';
import type {
  Lang,
  LoadoutEvent,
  MatchListItem,
  MatchSummaryResponse,
  MetaResponse,
  RoundReplayResponse,
} from '../types';
import RadarCanvas, { samplePlayerPath } from './RadarCanvas';

interface Props {
  meta: MetaResponse;
  lang: Lang;
  initialMatchKey?: string;
  initialRound?: number;
  initialSecond?: number;
}

type DetailTab = 'events' | 'debrief' | 'economy';

function normItem(item: string): string {
  return String(item || '').trim().toLowerCase().replace(/_/g, '-').replace(/\s+/g, ' ');
}

const GRENADE_SHORT: Record<Lang, Record<string, string>> = {
  zh: { smoke: '烟', flash: '闪', he: '雷', fire: '火', decoy: '诱' },
  en: { smoke: 'SMK', flash: 'FLS', he: 'HE', fire: 'MOL', decoy: 'DEC' },
};

const GRENADE_STYLE: Record<string, string> = {
  smoke: 'bg-[#e6eaee] text-[#3a4552] border-[#c4ccd4]',
  flash: 'bg-[#fcf4d9] text-[#7a5a14] border-[#e6cf80]',
  he: 'bg-[#e3f0ea] text-[#225845] border-[#a8d0be]',
  fire: 'bg-[#fbe6e2] text-[#9b2f1f] border-[#e3b2a8]',
  decoy: 'bg-[#f0ebf8] text-[#563e7c] border-[#cfc2e4]',
};

function ObHudColumn({
  side,
  replay,
  time,
  lang,
}: {
  side: 'T' | 'CT';
  replay: RoundReplayResponse;
  time: number;
  lang: Lang;
}) {
  const t = UI_TEXT[lang];
  if (!replay.loadoutTimeline.available) return null;

  const latestByPlayer: Record<string, LoadoutEvent> = {};
  for (const e of replay.loadoutTimeline.events) {
    if (e.seconds <= time && e.side === side) latestByPlayer[e.player] = e;
  }
  const list = Object.values(latestByPlayer).sort((a, b) => a.player.localeCompare(b.player));
  const totalEq = list.reduce((sum, p) => sum + (p.current_equip_value ?? 0), 0);
  const rules = replay.hudRules;
  const skipSet = new Set(rules.skip);
  const primarySet = new Set(rules.primary);
  const secondarySet = new Set(rules.secondary);

  const hpMap: Record<string, number> = {};
  for (const pl of replay.players) {
    const pt = samplePlayerPath(pl.path, time);
    hpMap[pl.name] = pt ? pt.hp : 0;
  }

  return (
    <div
      className={`flex flex-col overflow-hidden rounded-lg border border-[var(--border)] bg-[var(--surface)] shadow-sm ${
        side === 'T' ? 'border-l-4 border-l-[var(--t)]' : 'border-r-4 border-r-[var(--ct)]'
      }`}
    >
      <div
        className={`flex items-center justify-between border-b border-[var(--border)] bg-[var(--surface-2)] px-3 py-2 text-xs font-bold ${
          side === 'T' ? 'text-[var(--t)]' : 'flex-row-reverse text-[var(--ct)]'
        }`}
      >
        <span>{side === 'T' ? (lang === 'zh' ? 'T 方' : 'T Side') : lang === 'zh' ? 'CT 方' : 'CT Side'}</span>
        <span className="mono font-medium text-[var(--muted)] tabular">
          {t.totalEq} ${totalEq.toLocaleString()}
        </span>
      </div>
      <div className="flex flex-1 flex-col divide-y divide-[var(--border)]">
        {list.map((p) => {
          const inv = p.inventory || [];
          const hp = p.player in hpMap ? hpMap[p.player] : inv.length > 0 ? 100 : 0;
          const alive = hp > 0 && inv.length > 0;
          let primary = '';
          let secondary = '';
          let c4 = false;
          const grenCounts: Record<string, { label: string; kind: string; n: number }> = {};
          for (const raw of inv) {
            const k = normItem(raw);
            if (k === 'c4' || k === 'c4 explosive') {
              c4 = true;
              continue;
            }
            const g = rules.grenades[k];
            if (g) {
              const kind = g[1];
              const badge = GRENADE_SHORT[lang][kind] ?? g[0];
              const gk = `${badge}|${kind}`;
              grenCounts[gk] = grenCounts[gk]
                ? { ...grenCounts[gk], n: grenCounts[gk].n + 1 }
                : { label: badge, kind, n: 1 };
              continue;
            }
            if (skipSet.has(k)) continue;
            if (primarySet.has(k)) primary = raw;
            else if (!secondary && secondarySet.has(k)) secondary = raw;
          }
          const weapon = primary || secondary || '—';
          const armorBits = [
            p.armor && p.armor > 0 ? `A${p.armor}` : '',
            p.has_helmet ? 'H' : '',
            p.has_defuser ? 'K' : '',
          ]
            .filter(Boolean)
            .join(' ');
          return (
            <div
              key={p.player}
              className={`flex flex-1 flex-col justify-center gap-1.5 px-3 py-2.5 transition-opacity ${alive ? '' : 'opacity-40'}`}
            >
              <div className={`flex items-baseline gap-2 ${side === 'CT' ? 'flex-row-reverse' : ''}`}>
                <span className="truncate text-[14px] font-bold text-[var(--text)]">{p.player}</span>
                <span className={`mono text-xs font-semibold tabular ${hp <= 40 && alive ? 'text-[var(--kill)]' : 'text-[var(--muted)]'}`}>
                  {alive ? `${hp}` : t.dead}
                </span>
                <span className={`truncate text-[13px] font-medium text-[var(--text)] ${side === 'CT' ? 'mr-auto' : 'ml-auto'}`}>
                  {alive ? weapon : '—'}
                  {alive && c4 ? <span className="ml-1 font-bold text-[var(--kill)]">C4</span> : null}
                </span>
              </div>
              <div className="h-1 w-full overflow-hidden rounded-full bg-[var(--surface-3)]">
                <div
                  className="h-full rounded-full"
                  style={{
                    width: `${alive ? Math.min(100, hp) : 0}%`,
                    background: alive && hp <= 40 ? 'var(--kill)' : side === 'T' ? 'var(--t)' : 'var(--ct)',
                    marginLeft: side === 'CT' ? 'auto' : 0,
                  }}
                />
              </div>
              <div className={`flex flex-wrap items-center gap-1.5 text-xs ${side === 'CT' ? 'justify-end' : ''}`}>
                {alive
                  ? Object.values(grenCounts).map((g) => (
                      <span
                        key={g.label}
                        className={`mono rounded border px-1.5 py-0.5 text-[11px] font-semibold ${GRENADE_STYLE[g.kind] ?? 'bg-[var(--surface-2)] text-[var(--text)] border-[var(--border)]'}`}
                      >
                        {g.label}
                        {g.n > 1 ? `×${g.n}` : ''}
                      </span>
                    ))
                  : null}
                {alive && armorBits ? <span className="mono text-[11px] text-[var(--muted)]">{armorBits}</span> : null}
                {p.freeze_account != null ? (
                  <span className={`mono text-xs tabular text-[var(--dim)] ${side === 'CT' ? 'mr-auto' : 'ml-auto'}`}>
                    ${p.freeze_account.toLocaleString()}
                  </span>
                ) : null}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}

function AliveCurve({
  replay,
  time,
  onSeek,
  lang,
}: {
  replay: RoundReplayResponse;
  time: number;
  onSeek: (sec: number) => void;
  lang: Lang;
}) {
  const width = 900;
  const height = 104;
  const padL = 28;
  const padR = 12;
  const padT = 12;
  const padB = 22;
  const maxT = Math.max(replay.maximum, 10);
  const sx = (sec: number) => padL + (Math.max(0, Math.min(maxT, sec)) / maxT) * (width - padL - padR);
  const sy = (n: number) => padT + ((5 - n) / 5) * (height - padT - padB);

  const stepPath = (pts: [number, number][]) => {
    if (!pts.length) return '';
    let d = `M ${sx(pts[0][0])} ${sy(pts[0][1])}`;
    for (let i = 1; i < pts.length; i++) {
      d += ` H ${sx(pts[i][0])} V ${sy(pts[i][1])}`;
    }
    return d;
  };

  const handleClick = (e: React.MouseEvent<SVGSVGElement>) => {
    const rect = e.currentTarget.getBoundingClientRect();
    const px = ((e.clientX - rect.left) / rect.width) * width;
    const sec = ((px - padL) / (width - padL - padR)) * maxT;
    onSeek(Math.max(0, Math.min(maxT, sec)));
  };

  return (
    <svg
      viewBox={`0 0 ${width} ${height}`}
      onClick={handleClick}
      className="h-[104px] w-full cursor-pointer rounded-md border border-[var(--border)] bg-[var(--surface-2)]"
    >
      {[0, 2, 5].map((n) => (
        <g key={n}>
          <line x1={padL} x2={width - padR} y1={sy(n)} y2={sy(n)} stroke="rgba(45,38,28,0.1)" />
          <text x={padL - 8} y={sy(n) + 4} textAnchor="end" fill="#5c5448" fontSize="12" fontWeight="600">
            {n}
          </text>
        </g>
      ))}
      <path d={stepPath(replay.curves.t)} fill="none" stroke="#c46d27" strokeWidth="2.5" />
      <path d={stepPath(replay.curves.ct)} fill="none" stroke="#2e6796" strokeWidth="2.5" />
      {replay.curves.markers.map((m, idx) => (
        <circle
          key={idx}
          cx={sx(m.t)}
          cy={m.kind === 'kill' ? padT + 2 : height - padB - 2}
          r={m.kind === 'kill' ? 4 : 4.5}
          fill={m.kind === 'kill' ? (m.actor_side === 'T' ? '#c46d27' : '#2e6796') : '#2c6e58'}
          stroke="#fffdf8"
          strokeWidth="1.2"
        >
          <title>
            {fmtClock(m.t)} · {m.actor} {m.kind === 'kill' ? (lang === 'en' ? '→ ' : '击杀 ') + m.victim : m.kind}
          </title>
        </circle>
      ))}
      <line x1={sx(time)} x2={sx(time)} y1={padT} y2={height - padB} stroke="#1f1c18" strokeDasharray="3 2" strokeWidth="1.5" opacity="0.7" />
    </svg>
  );
}

export default function MatchReplay({ meta, lang, initialMatchKey, initialRound, initialSecond }: Props) {
  const t = UI_TEXT[lang];
  // Collapsed by default so the replay stage stays spacious and uncluttered.
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [query, setQuery] = useState('');
  const [mapFilter, setMapFilter] = useState('all');
  const [matches, setMatches] = useState<MatchListItem[]>([]);
  const [matchKey, setMatchKey] = useState<string>(initialMatchKey || 'showcase');
  const [summary, setSummary] = useState<MatchSummaryResponse | null>(null);
  const [roundNum, setRoundNum] = useState<number>(initialRound || 1);
  const [replay, setReplay] = useState<RoundReplayResponse | null>(null);
  const [loadingReplay, setLoadingReplay] = useState(false);

  // Utility ON by default per user request.
  const [time, setTime] = useState(initialSecond ?? 0);
  const [playing, setPlaying] = useState(false);
  const [speed, setSpeed] = useState(1);
  const [showTrails, setShowTrails] = useState(true);
  const [showKills, setShowKills] = useState(true);
  const [showUtility, setShowUtility] = useState(true);
  const [showNames, setShowNames] = useState(true);
  const [detailTab, setDetailTab] = useState<DetailTab>('events');

  const pendingSeekRef = useRef<number | null>(initialSecond ?? null);

  useEffect(() => {
    if (initialMatchKey) {
      setMatchKey(initialMatchKey);
      if (initialRound) setRoundNum(initialRound);
      if (initialSecond != null) pendingSeekRef.current = initialSecond;
    }
  }, [initialMatchKey, initialRound, initialSecond]);

  useEffect(() => {
    let cancelled = false;
    fetchMatches({ q: query, map: mapFilter, playableOnly: true })
      .then((res) => {
        if (!cancelled) setMatches(res.items);
      })
      .catch(() => {});
    return () => {
      cancelled = true;
    };
  }, [query, mapFilter]);

  useEffect(() => {
    if (!matchKey) return;
    let cancelled = false;
    fetchMatchSummary(matchKey)
      .then((res) => {
        if (cancelled) return;
        setSummary(res);
        setRoundNum((prev) => (res.rounds.some((r) => r.round === prev) ? prev : res.rounds[0]?.round ?? 1));
      })
      .catch(() => {
        if (!cancelled && matchKey === 'showcase' && matches[0]) {
          setMatchKey(matches[0].key);
        }
      });
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [matchKey]);

  useEffect(() => {
    if (!matchKey || !roundNum) return;
    let cancelled = false;
    setPlaying(false);
    setLoadingReplay(true);
    fetchRoundReplay(matchKey, roundNum, lang)
      .then((res) => {
        if (cancelled) return;
        setReplay(res);
        if (pendingSeekRef.current != null) {
          setTime(Math.max(0, Math.min(res.maximum, pendingSeekRef.current)));
          pendingSeekRef.current = null;
        } else {
          setTime((prev) => (prev > res.maximum ? 0 : prev));
        }
      })
      .catch(() => {})
      .finally(() => {
        if (!cancelled) setLoadingReplay(false);
      });
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [matchKey, roundNum]);

  useEffect(() => {
    if (!playing || !replay) return;
    let raf = 0;
    let last = performance.now();
    const tick = (now: number) => {
      const dt = Math.min((now - last) / 1000, 0.1);
      last = now;
      setTime((prev) => {
        const next = prev + dt * speed;
        if (next >= replay.maximum) {
          setPlaying(false);
          return replay.maximum;
        }
        return next;
      });
      raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [playing, speed, replay]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const tag = (e.target as HTMLElement)?.tagName;
      if (tag === 'INPUT' || tag === 'SELECT' || tag === 'TEXTAREA') return;
      if (e.code === 'Space') {
        e.preventDefault();
        setPlaying((p) => !p);
      } else if (e.code === 'ArrowLeft') {
        e.preventDefault();
        setTime((v) => Math.max(0, v - 1));
      } else if (e.code === 'ArrowRight') {
        e.preventDefault();
        setTime((v) => Math.min(replay?.maximum ?? 999, v + 1));
      } else if (e.key === '[') {
        stepRound(-1);
      } else if (e.key === ']') {
        stepRound(1);
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [replay, summary, roundNum]);

  const stepRound = (delta: number) => {
    if (!summary) return;
    const idx = summary.rounds.findIndex((r) => r.round === roundNum);
    if (idx < 0) return;
    const next = summary.rounds[Math.max(0, Math.min(summary.rounds.length - 1, idx + delta))];
    pendingSeekRef.current = 0;
    setRoundNum(next.round);
  };

  const timelineEvents = useMemo(() => {
    if (!replay) return [];
    const list: { t: number; kind: string; text: string }[] = [];
    for (const k of replay.kills) {
      list.push({
        t: k.t,
        kind: 'kill',
        text: `${k.attacker} ${t.killed} ${k.victim} · ${lang === 'en' ? k.weapon_en : k.weapon_zh}`,
      });
    }
    for (const b of replay.bombEvents) {
      const ev = b.event.toLowerCase();
      const act = ev.includes('plant') ? t.planted : ev.includes('defuse') ? t.defused : ev.includes('deton') ? t.detonated : b.event;
      list.push({ t: b.t, kind: 'bomb', text: `${b.player ? `${b.player} ` : ''}${act}${b.site ? ` · ${b.site}` : ''}` });
    }
    return list.sort((a, b) => a.t - b.t);
  }, [replay, lang, t]);

  const clockLabel = replay
    ? replay.bombPlant != null && time >= replay.bombPlant
      ? { label: t.clockBomb, value: Math.max(0, replay.bombClock - (time - replay.bombPlant)), bomb: true }
      : { label: t.clockRound, value: Math.max(0, replay.roundClock - time), bomb: false }
    : { label: t.clockRound, value: 115, bomb: false };

  return (
    <div className="relative space-y-3">
      {/* Slide-over Match Picker Drawer */}
      {drawerOpen ? (
        <div className="rounded-lg border border-[var(--border-strong)] bg-[var(--surface)] p-3 shadow-md">
          <div className="mb-2.5 flex flex-wrap items-center gap-2">
            <span className="text-sm font-semibold text-[var(--text)]">
              {matches.filter((m) => !m.is_showcase).length} {lang === 'zh' ? '场比赛' : 'matches'}
              {matches.some((m) => m.is_showcase) ? (
                <span className="ml-1.5 text-xs font-normal text-[var(--dim)]">
                  {lang === 'zh' ? '+1 演示' : '+1 demo'}
                </span>
              ) : null}
            </span>
            <div className="relative min-w-[220px] flex-1">
              <Search size={14} className="pointer-events-none absolute left-2.5 top-2.5 text-[var(--dim)]" />
              <input
                type="search"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder={t.searchMatches}
                className="h-9 w-full pl-8 pr-3 text-sm"
              />
            </div>
            <select
              aria-label={t.map}
              value={mapFilter}
              onChange={(e) => setMapFilter(e.target.value)}
              className="h-9 px-3 text-sm"
            >
              <option value="all">{t.allMaps}</option>
              {meta.maps.map((m) => (
                <option key={m.id} value={m.id}>
                  {m.label}
                </option>
              ))}
            </select>
            <button
              type="button"
              onClick={() => setDrawerOpen(false)}
              className="inline-flex h-9 items-center gap-1 rounded-md border border-[var(--border-strong)] px-3 text-xs text-[var(--muted)] hover:text-[var(--text)]"
              title={lang === 'zh' ? '收起列表' : 'Collapse'}
            >
              <X size={14} />
              {lang === 'zh' ? '收起' : 'Close'}
            </button>
          </div>
          <div className="grid max-h-[240px] grid-cols-1 gap-1.5 overflow-y-auto pr-1 sm:grid-cols-2 lg:grid-cols-3">
            {matches.map((m) => {
              const active = m.key === matchKey;
              return (
                <button
                  key={m.key}
                  type="button"
                  onClick={() => {
                    pendingSeekRef.current = 0;
                    setMatchKey(m.key);
                    setDrawerOpen(false);
                  }}
                  className={`rounded-md border px-3 py-2 text-left transition-colors ${
                    active
                      ? 'border-[var(--accent)] bg-[var(--accent-soft)]'
                      : 'border-[var(--border)] bg-[var(--surface-2)] hover:border-[var(--border-strong)]'
                  }`}
                >
                  <div className="flex items-center justify-between gap-2 text-sm font-semibold text-[var(--text)]">
                    <span className="truncate">
                      {m.team_a} vs {m.team_b}
                    </span>
                    <span className="mono shrink-0 text-xs font-medium text-[var(--muted)]">{m.map_label}</span>
                  </div>
                  <div className="mt-0.5 flex items-center justify-between gap-1 text-xs text-[var(--dim)]">
                    <span className="truncate">{m.event}</span>
                    {m.is_showcase ? (
                      <span className="shrink-0 rounded bg-[var(--accent-soft)] px-1.5 py-0.5 text-[11px] font-medium text-[var(--accent)]">
                        {t.showcaseTag}
                      </span>
                    ) : null}
                  </div>
                </button>
              );
            })}
          </div>
        </div>
      ) : null}

      {/* Clean Scoreboard Header */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-[var(--border)] bg-[var(--surface)] px-4 py-2.5 shadow-sm">
        <div className="flex flex-wrap items-center gap-3">
          <button
            type="button"
            onClick={() => setDrawerOpen((v) => !v)}
            className="inline-flex h-9 items-center gap-1.5 rounded-md border border-[var(--border-strong)] bg-[var(--surface-2)] px-3 text-sm font-medium text-[var(--text)] hover:bg-[var(--surface-3)]"
          >
            <ListFilter size={15} />
            {lang === 'zh' ? '切换比赛' : 'Matches'}
          </button>
          {summary ? (
            <div className="flex items-center gap-2.5 text-base">
              <span className={`font-bold ${summary.winner === summary.team_a ? 'text-[var(--text)]' : 'text-[var(--muted)]'}`}>
                {summary.team_a}
              </span>
              <span className="mono rounded-md bg-[var(--surface-3)] px-2.5 py-0.5 font-bold tabular text-[var(--text)]">
                {summary.score_a} : {summary.score_b}
              </span>
              <span className={`font-bold ${summary.winner === summary.team_b ? 'text-[var(--text)]' : 'text-[var(--muted)]'}`}>
                {summary.team_b}
              </span>
              <span className="mono rounded-md border border-[var(--border)] bg-[var(--surface-2)] px-2 py-0.5 text-xs font-semibold text-[var(--muted)]">
                {summary.map_label}
              </span>
            </div>
          ) : (
            <span className="text-sm text-[var(--muted)]">{t.loading}</span>
          )}
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => stepRound(-1)}
            className="inline-flex h-9 w-9 items-center justify-center rounded-md border border-[var(--border-strong)] bg-[var(--surface-2)] text-[var(--text)] hover:bg-[var(--surface-3)]"
          >
            <ChevronLeft size={18} />
          </button>
          <span className="mono min-w-[52px] text-center text-sm font-bold tabular text-[var(--text)]">
            R{String(roundNum).padStart(2, '0')}
          </span>
          <button
            type="button"
            onClick={() => stepRound(1)}
            className="inline-flex h-9 w-9 items-center justify-center rounded-md border border-[var(--border-strong)] bg-[var(--surface-2)] text-[var(--text)] hover:bg-[var(--surface-3)]"
          >
            <ChevronRight size={18} />
          </button>
        </div>
      </div>

      {/* Clickable R01..RN strip */}
      {summary ? (
        <div className="flex gap-1.5 overflow-x-auto pb-0.5">
          {summary.rounds.map((r) => {
            const active = r.round === roundNum;
            const isT = r.winning_side === 'T';
            return (
              <button
                key={r.round}
                type="button"
                onClick={() => {
                  pendingSeekRef.current = 0;
                  setRoundNum(r.round);
                }}
                title={`R${r.round} · ${r.winner} (${r.score_a}:${r.score_b})`}
                className={`mono h-8 min-w-[30px] flex-1 rounded-md text-xs font-bold tabular text-white transition-all ${
                  isT ? 'bg-[var(--t)]' : 'bg-[var(--ct)]'
                } ${active ? 'ring-2 ring-[var(--text)] opacity-100 shadow-sm' : 'opacity-60 hover:opacity-95'}`}
              >
                {r.round}
              </button>
            );
          })}
        </div>
      ) : null}

      {/* Native 3-column OB HUD + RadarCanvas */}
      {replay ? (
        <>
          <div className="grid grid-cols-1 items-stretch gap-3 md:grid-cols-[minmax(200px,1fr)_minmax(380px,580px)_minmax(200px,1fr)]">
            <ObHudColumn side="T" replay={replay} time={time} lang={lang} />
            <div className="relative">
              <RadarCanvas
                replay={replay}
                time={time}
                lang={lang}
                showTrails={showTrails}
                showKills={showKills}
                showUtility={showUtility}
                showNames={showNames}
              />
              {loadingReplay ? (
                <div className="absolute inset-0 flex items-center justify-center rounded-lg bg-black/35 text-sm text-white">
                  {t.loading}
                </div>
              ) : null}
            </div>
            <ObHudColumn side="CT" replay={replay} time={time} lang={lang} />
          </div>

          {/* Spacious Playback & Layer Toolbar */}
          <div className="rounded-lg border border-[var(--border)] bg-[var(--surface)] px-4 py-3 shadow-sm">
            <div className="flex flex-wrap items-center gap-2.5">
              <button
                type="button"
                onClick={() => setTime((v) => Math.max(0, v - 5))}
                className="mono h-9 rounded-md border border-[var(--border-strong)] bg-[var(--surface-2)] px-3 text-sm font-medium text-[var(--text)] hover:bg-[var(--surface-3)]"
              >
                −5s
              </button>
              <button
                type="button"
                onClick={() => {
                  if (time >= replay.maximum) setTime(0);
                  setPlaying((p) => !p);
                }}
                className="inline-flex h-9 items-center gap-1.5 rounded-md bg-[var(--accent)] px-4 text-sm font-semibold text-white hover:opacity-90"
              >
                {playing ? <Pause size={15} /> : <Play size={15} fill="currentColor" />}
                {playing ? t.pause : t.play}
              </button>
              <button
                type="button"
                onClick={() => setTime((v) => Math.min(replay.maximum, v + 5))}
                className="mono h-9 rounded-md border border-[var(--border-strong)] bg-[var(--surface-2)] px-3 text-sm font-medium text-[var(--text)] hover:bg-[var(--surface-3)]"
              >
                +5s
              </button>

              <div className="flex overflow-hidden rounded-md border border-[var(--border-strong)]">
                {[0.5, 1, 2, 4].map((s) => (
                  <button
                    key={s}
                    type="button"
                    onClick={() => setSpeed(s)}
                    className={`mono h-9 px-2.5 text-xs ${
                      speed === s
                        ? 'bg-[var(--text)] font-bold text-[var(--surface)]'
                        : 'bg-[var(--surface-2)] text-[var(--muted)] hover:text-[var(--text)]'
                    }`}
                  >
                    {s}×
                  </button>
                ))}
              </div>

              <div className="mono flex items-center gap-2.5 text-sm tabular text-[var(--muted)]">
                <span className="font-bold text-[var(--text)]">{fmtClock(time)}</span>
                <span>/ {fmtClock(replay.maximum)}</span>
                <span className={clockLabel.bomb ? 'font-bold text-[var(--kill)]' : ''}>
                  {clockLabel.label} {fmtClock(clockLabel.value, true)}
                </span>
              </div>

              <div className="ml-auto flex flex-wrap items-center gap-1.5">
                {[
                  { key: 'trails', label: t.layerTrails, on: showTrails, set: setShowTrails },
                  { key: 'kills', label: t.layerKills, on: showKills, set: setShowKills },
                  { key: 'util', label: t.layerUtility, on: showUtility, set: setShowUtility },
                  { key: 'names', label: t.layerNames, on: showNames, set: setShowNames },
                ].map((item) => (
                  <button
                    key={item.key}
                    type="button"
                    onClick={() => item.set(!item.on)}
                    className={`h-8 rounded-md border px-3 text-xs font-semibold transition-colors ${
                      item.on
                        ? 'border-[var(--accent)] bg-[var(--accent-soft)] text-[var(--accent)]'
                        : 'border-[var(--border)] bg-[var(--surface-2)] text-[var(--dim)] hover:text-[var(--muted)]'
                    }`}
                  >
                    {item.label}
                  </button>
                ))}
              </div>
            </div>

            <div className="relative mt-3 flex h-6 items-center">
              <input
                type="range"
                min={0}
                max={replay.maximum}
                step={0.05}
                value={time}
                onChange={(e) => setTime(Number(e.target.value))}
                className="h-1.5 w-full cursor-pointer appearance-none rounded-full bg-[var(--surface-3)] accent-[#2c6e58]"
              />
              {replay.kills.map((k, idx) => (
                <button
                  key={idx}
                  type="button"
                  onClick={() => setTime(k.t)}
                  style={{ left: `${(k.t / Math.max(0.1, replay.maximum)) * 100}%` }}
                  title={`${fmtClock(k.t)} · ${k.attacker} → ${k.victim}`}
                  className="absolute top-1.5 h-3 w-3 -translate-x-1/2 rounded-full border-2 border-[var(--surface)] bg-[var(--kill)] hover:scale-125"
                />
              ))}
            </div>

            <div className="mt-2">
              <AliveCurve replay={replay} time={time} onSeek={(sec) => setTime(sec)} lang={lang} />
            </div>
            <p className="mt-1.5 text-right text-xs text-[var(--dim)]">{t.shortcuts}</p>
          </div>

          {/* Bottom tabs */}
          <div className="rounded-lg border border-[var(--border)] bg-[var(--surface)] p-4 shadow-sm">
            <div className="mb-3 flex gap-1.5 border-b border-[var(--border)] pb-2.5">
              {(
                [
                  ['events', t.tabTimeline],
                  ['debrief', t.tabDebrief],
                  ['economy', t.tabEconomy],
                ] as [DetailTab, string][]
              ).map(([id, label]) => (
                <button
                  key={id}
                  type="button"
                  onClick={() => setDetailTab(id)}
                  className={`h-8 rounded-md px-3.5 text-sm font-medium ${
                    detailTab === id
                      ? 'bg-[var(--accent-soft)] font-semibold text-[var(--accent)] ring-1 ring-[var(--accent)]/30'
                      : 'text-[var(--muted)] hover:bg-[var(--surface-2)] hover:text-[var(--text)]'
                  }`}
                >
                  {label}
                </button>
              ))}
            </div>

            {detailTab === 'events' ? (
              timelineEvents.length === 0 ? (
                <p className="py-3 text-sm text-[var(--muted)]">{t.emptyEvents}</p>
              ) : (
                <div className="space-y-1">
                  {timelineEvents.map((ev, idx) => (
                    <button
                      key={idx}
                      type="button"
                      onClick={() => setTime(ev.t)}
                      className={`flex w-full items-center gap-3 rounded-md px-2.5 py-1.5 text-left text-sm hover:bg-[var(--surface-2)] ${
                        ev.t <= time ? 'text-[var(--text)]' : 'text-[var(--dim)]'
                      }`}
                    >
                      <span className="mono w-12 text-right tabular">{fmtClock(ev.t)}</span>
                      <span
                        className={`h-2.5 w-2.5 shrink-0 rounded-full ${
                          ev.kind === 'kill' ? 'bg-[var(--kill)]' : 'bg-[var(--accent)]'
                        }`}
                      />
                      <span>{ev.text}</span>
                    </button>
                  ))}
                </div>
              )
            ) : detailTab === 'debrief' && summary ? (
              <div className="space-y-5">
                <div>
                  <h3 className="mb-2 text-sm font-semibold text-[var(--text)]">{t.firstKillConv}</h3>
                  <div className="space-y-2">
                    {summary.conversion.map((c) => (
                      <div key={c.team} className="grid grid-cols-[140px_1fr_110px] items-center gap-3 text-sm">
                        <span className="truncate font-semibold text-[var(--text)]">{c.team}</span>
                        <div className="h-2.5 overflow-hidden rounded-full bg-[var(--surface-3)]">
                          <div className="h-full rounded-full bg-[var(--accent)]" style={{ width: `${Math.min(100, c.rate * 100)}%` }} />
                        </div>
                        <span className="mono text-right text-xs tabular text-[var(--muted)]">
                          {c.converted}/{c.first_kills} ({Math.round(c.rate * 100)}%)
                        </span>
                      </div>
                    ))}
                  </div>
                </div>

                <div>
                  <h3 className="mb-2 text-sm font-semibold text-[var(--text)]">{t.contactIndex}</h3>
                  <div className="overflow-x-auto">
                    <table className="w-full border-collapse text-sm">
                      <thead>
                        <tr className="border-b border-[var(--border-strong)] bg-[var(--surface-2)] text-[var(--muted)]">
                          <th className="px-3 py-2 text-left">{t.roundCol}</th>
                          <th className="px-3 py-2 text-left">{t.halfCol}</th>
                          <th className="px-3 py-2 text-left">{t.timeCol}</th>
                          <th className="px-3 py-2 text-left">{t.duelCol}</th>
                          <th className="px-3 py-2 text-left">{t.areaCol}</th>
                          <th className="px-3 py-2 text-left">{t.winnerCol}</th>
                        </tr>
                      </thead>
                      <tbody>
                        {summary.contacts.map((c) => (
                          <tr
                            key={c.round}
                            onClick={() => {
                              pendingSeekRef.current = Math.max(0, c.seconds - 3);
                              setRoundNum(c.round);
                              setDetailTab('events');
                            }}
                            className="cursor-pointer border-b border-[var(--border)]/60 hover:bg-[var(--surface-2)]"
                          >
                            <td className="mono px-3 py-2 tabular">R{String(c.round).padStart(2, '0')}</td>
                            <td className="mono px-3 py-2 text-[var(--muted)]">{c.side_a}</td>
                            <td className="mono px-3 py-2 tabular">{fmtSec(c.seconds)}</td>
                            <td className="px-3 py-2 font-medium">
                              {c.killer} → {c.victim}
                            </td>
                            <td className="px-3 py-2 text-[var(--muted)]">
                              {lang === 'en' ? `${c.killer_area || '—'} → ${c.victim_area || '—'}` : `${c.killer_area_zh || '—'} → ${c.victim_area_zh || '—'}`}
                            </td>
                            <td className="px-3 py-2">{c.winner}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>

                {summary.utility.length > 0 ? (
                  <div>
                    <h3 className="mb-2 text-sm font-semibold text-[var(--text)]">{t.utilityImpact}</h3>
                    <div className="overflow-x-auto">
                      <table className="w-full border-collapse text-sm">
                        <thead>
                          <tr className="border-b border-[var(--border-strong)] bg-[var(--surface-2)] text-[var(--muted)]">
                            <th className="px-3 py-2 text-left">{t.teamCol}</th>
                            <th className="px-3 py-2 text-left">{t.halfCol}</th>
                            <th className="px-3 py-2 text-left">{t.layerUtility}</th>
                            <th className="px-3 py-2 text-right">{t.throwsCol}</th>
                            <th className="px-3 py-2 text-right">{t.directCol}</th>
                            <th className="px-3 py-2 text-right">{t.dmgCol}</th>
                            <th className="px-3 py-2 text-right">{t.flashAstCol}</th>
                          </tr>
                        </thead>
                        <tbody>
                          {summary.utility.map((u, idx) => (
                            <tr key={idx} className="border-b border-[var(--border)]/60">
                              <td className="px-3 py-1.5">{u.team}</td>
                              <td className="mono px-3 py-1.5 text-[var(--muted)]">{u.side}</td>
                              <td className="px-3 py-1.5">{utilLabel(u.type, lang)}</td>
                              <td className="mono px-3 py-1.5 text-right tabular">{u.throws}</td>
                              <td className="mono px-3 py-1.5 text-right tabular">{u.direct_throws}</td>
                              <td className="mono px-3 py-1.5 text-right tabular">{u.damage}</td>
                              <td className="mono px-3 py-1.5 text-right tabular">{u.flash_assists}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  </div>
                ) : null}
              </div>
            ) : replay.economy.length === 0 ? (
              <p className="py-3 text-sm text-[var(--muted)]">{t.noEconomy}</p>
            ) : (
              <div className="grid grid-cols-1 gap-3 lg:grid-cols-2">
                {replay.economy.map((team) => (
                  <div key={team.team} className="overflow-hidden rounded-md border border-[var(--border)]">
                    <div className="flex items-center justify-between bg-[var(--surface-2)] px-3 py-2 text-sm">
                      <span className="font-semibold text-[var(--text)]">
                        {team.team} ({team.side})
                      </span>
                      <span className="font-semibold text-[var(--accent)]">{econLabel(team.label, lang)}</span>
                    </div>
                    <table className="w-full border-collapse text-xs">
                      <thead>
                        <tr className="border-b border-[var(--border)] text-[var(--dim)]">
                          <th className="px-3 py-1.5 text-left">{t.playerCol}</th>
                          <th className="px-3 py-1.5 text-left">{t.gearCol}</th>
                          <th className="px-3 py-1.5 text-right">{t.valueCol}</th>
                          <th className="px-3 py-1.5 text-right">{t.cashCol}</th>
                        </tr>
                      </thead>
                      <tbody>
                        {team.players.map((p) => (
                          <tr key={p.player} className="border-b border-[var(--border)]/50">
                            <td className="px-3 py-1.5 font-medium text-[var(--text)]">{p.player}</td>
                            <td className="max-w-[200px] truncate px-3 py-1.5 text-[var(--muted)]">
                              {[p.primary, ...p.other, ...p.grenades].filter(Boolean).join(', ') || '—'}
                            </td>
                            <td className="mono px-3 py-1.5 text-right tabular">
                              {p.equip_value != null ? `$${p.equip_value.toLocaleString()}` : '—'}
                            </td>
                            <td className="mono px-3 py-1.5 text-right tabular text-[var(--muted)]">
                              {p.cash_after != null ? `$${p.cash_after.toLocaleString()}` : '—'}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                ))}
              </div>
            )}
          </div>
        </>
      ) : (
        <div className="py-16 text-center text-sm text-[var(--muted)]">{t.loading}</div>
      )}
    </div>
  );
}
