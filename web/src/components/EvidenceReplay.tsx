import { useEffect, useMemo, useState } from 'react';
import { ArrowLeft, Pause, Play, RotateCcw } from 'lucide-react';
import { fetchDust2Replay } from '../api_dust2';
import type { RoundReplayResponse } from '../types';
import type { Lang, ReplayOpenContext, ReplayRosterPlayer } from '../types_dust2';
import RadarCanvas, { samplePlayerPath } from './RadarCanvas';

interface Props {
  context: ReplayOpenContext;
  lang: Lang;
  onClose: () => void;
}

type EnrichedReplay = RoundReplayResponse & {
  event?: string;
  team_a?: string;
  team_b?: string;
  roster?: ReplayRosterPlayer[];
};

const GREN_DOT: Record<string, { color: string; short: string }> = {
  smoke: { color: '#9aa6b2', short: '烟' },
  flash: { color: '#d4a92a', short: '闪' },
  he: { color: '#cf6b2b', short: '雷' },
  molotov: { color: '#c84b28', short: '火' },
  decoy: { color: '#8f7bb8', short: '诱' },
};

function fmtSec(s: number): string {
  const sec = Math.max(0, Math.floor(s));
  const m = Math.floor(sec / 60);
  return `${m}:${String(sec % 60).padStart(2, '0')}`;
}

function fmtMoney(v: number): string {
  return `$${v.toLocaleString()}`;
}

export default function EvidenceReplay({ context, lang, onClose }: Props) {
  const [replay, setReplay] = useState<EnrichedReplay | null>(null);
  const [error, setError] = useState('');
  const [time, setTime] = useState(context.startSecond);
  const [playing, setPlaying] = useState(false);
  const [speed, setSpeed] = useState(1);
  const [showUtility, setShowUtility] = useState(true);
  const [showTrails, setShowTrails] = useState(true);
  const [showKills, setShowKills] = useState(true);
  const [showNames, setShowNames] = useState(true);

  useEffect(() => {
    let alive = true;
    setReplay(null);
    setError('');
    setPlaying(false);
    fetchDust2Replay(context.matchKey, context.round, lang)
      .then((data) => {
        if (!alive) return;
        setReplay(data);
        setTime(Math.max(0, Math.min(data.maximum, context.startSecond)));
      })
      .catch((e) => {
        if (alive) setError(String(e));
      });
    return () => {
      alive = false;
    };
  }, [context.matchKey, context.round, context.startSecond, lang]);

  useEffect(() => {
    if (!playing || !replay) return;
    let raf = 0;
    let last = performance.now();
    const tick = (now: number) => {
      const dt = ((now - last) / 1000) * speed;
      last = now;
      setTime((prev) => {
        const next = prev + dt;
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
  }, [playing, replay, speed]);

  // Live per-player HP, alive status, kills in round, and remaining grenades
  const liveTeams = useMemo(() => {
    if (!replay) return { tTeam: '', ctTeam: '', tRows: [], ctRows: [], tAlive: 0, ctAlive: 0 };
    const playerMap = new Map(replay.players.map((p) => [p.name, p]));
    const baseRoster: ReplayRosterPlayer[] =
      replay.roster && replay.roster.length > 0
        ? replay.roster
        : replay.players.map((p) => ({
            name: p.name,
            team: p.team,
            side: p.side,
            armor: 0,
            has_helmet: false,
            has_defuser: false,
            equip_value: 0,
            cash_after_buy: 0,
            primary_weapon: '',
            start_grenades: [],
            death_t: null,
          }));

    const buildRow = (r: ReplayRosterPlayer) => {
      const pp = playerMap.get(r.name);
      const sample = pp ? samplePlayerPath(pp.path, time) : null;
      const killedByEvent = r.death_t != null && time >= r.death_t;
      const alive = !killedByEvent && sample !== null && sample.hp > 0;
      const hp = alive ? Math.round(sample.hp) : 0;
      const killsNow = replay.kills.filter((k) => k.attacker === r.name && k.t <= time).length;

      // Subtract thrown grenades from round-start inventory
      const remaining = [...(r.start_grenades ?? [])];
      for (const u of replay.utilities) {
        if (u.thrower === r.name && u.t <= time) {
          const idx = remaining.indexOf(u.type);
          if (idx >= 0) remaining.splice(idx, 1);
        }
      }
      return { ...r, alive, hp, killsNow, remaining };
    };

    const rows = baseRoster.map(buildRow);
    const tRows = rows.filter((x) => x.side === 'T');
    const ctRows = rows.filter((x) => x.side === 'CT');
    return {
      tTeam: tRows[0]?.team ?? 'T',
      ctTeam: ctRows[0]?.team ?? 'CT',
      tRows,
      ctRows,
      tAlive: tRows.filter((x) => x.alive).length,
      ctAlive: ctRows.filter((x) => x.alive).length,
    };
  }, [replay, time]);

  // Live CS2 round countdown clock / C4 bomb timer
  const clockInfo = useMemo(() => {
    if (!replay) return { label: '1:55', isBomb: false, site: '' };
    const plant = replay.bombPlant;
    if (plant != null && time >= plant) {
      const left = Math.max(0, (replay.bombClock || 40) - (time - plant));
      const pe = replay.bombEvents.find((b) => b.event === 'plant');
      return { label: `C4 ${fmtSec(left)}`, isBomb: true, site: pe?.site || '' };
    }
    const left = Math.max(0, (replay.roundClock || 115) - time);
    return { label: fmtSec(left), isBomb: false, site: '' };
  }, [replay, time]);

  const anchorPct = useMemo(() => {
    if (!replay || replay.maximum <= 0) return 0;
    return Math.max(0, Math.min(100, (context.anchorSecond / replay.maximum) * 100));
  }, [replay, context.anchorSecond]);

  const preStartPct = useMemo(() => {
    if (!replay || replay.maximum <= 0) return 0;
    return Math.max(0, Math.min(100, (Math.max(0, context.anchorSecond - 28) / replay.maximum) * 100));
  }, [replay, context.anchorSecond]);

  const gapStartPct = useMemo(() => {
    if (!replay || replay.maximum <= 0) return 0;
    return Math.max(0, Math.min(100, (Math.max(0, context.anchorSecond - 8) / replay.maximum) * 100));
  }, [replay, context.anchorSecond]);

  const phaseLabel = useMemo(() => {
    if (time < context.anchorSecond - 28) return lang === 'zh' ? '更早阶段' : 'Earlier';
    if (time < context.anchorSecond - 8) return lang === 'zh' ? '前置观察窗 [t-28s, t-8s)' : 'Tell window [t-28s, t-8s)';
    if (time < context.anchorSecond) return lang === 'zh' ? '隔离区 [t-8s, t)' : 'Buffer gap [t-8s, t)';
    return lang === 'zh' ? '爆弹 / 锚点之后' : 'At / after anchor';
  }, [time, context.anchorSecond, lang]);

  const roundEvents = useMemo(() => {
    if (!replay) return [];
    const items: { t: number; text: string; kind: string }[] = [];
    for (const u of replay.utilities) {
      if (u.t < Math.max(0, context.anchorSecond - 32) || u.t > context.anchorSecond + 18) continue;
      items.push({ t: u.t, text: `${u.thrower} · ${u.label}`, kind: u.type });
    }
    for (const k of replay.kills) {
      items.push({
        t: k.t,
        text: `${k.attacker} → ${k.victim} (${lang === 'zh' ? k.weapon_zh : k.weapon_en})`,
        kind: 'kill',
      });
    }
    items.sort((a, b) => a.t - b.t);
    return items;
  }, [replay, context.anchorSecond, lang]);

  const renderRosterCard = (side: 'T' | 'CT', teamName: string, rows: typeof liveTeams.tRows) => {
    const isT = side === 'T';
    const barColor = isT ? 'rgba(212, 130, 42, 0.24)' : 'rgba(75, 137, 196, 0.22)';
    const lowBarColor = 'rgba(201, 64, 62, 0.28)';
    return (
      <div className="overflow-hidden rounded-lg border border-[var(--border)] bg-[var(--surface)]">
        <div
          className={`flex items-center justify-between border-b border-[var(--border)] px-3 py-1.5 text-xs font-bold ${
            isT ? 'bg-[#fbf0e4] text-[var(--t)]' : 'bg-[#e6eff7] text-[var(--ct)]'
          }`}
        >
          <span className="truncate">{teamName}</span>
          <span className="mono tabular">
            {rows.filter((x) => x.alive).length} / {rows.length} {lang === 'zh' ? '存活' : 'alive'}
          </span>
        </div>
        <div className="divide-y divide-[var(--border)]">
          {rows.map((p) => {
            const hpPct = Math.max(0, Math.min(100, p.hp));
            return (
              <div
                key={p.name}
                className={`relative overflow-hidden px-3 py-2 text-xs ${p.alive ? '' : 'opacity-45'}`}
              >
                {/* Live HP fill background bar */}
                {p.alive ? (
                  <div
                    className="pointer-events-none absolute inset-y-0 left-0 transition-[width] duration-100"
                    style={{
                      width: `${hpPct}%`,
                      background: p.hp <= 35 ? lowBarColor : barColor,
                    }}
                  />
                ) : null}

                <div className="relative flex items-center justify-between gap-2">
                  <div className="min-w-0 flex items-center gap-1.5">
                    <span
                      className={`mono w-7 shrink-0 text-right font-bold tabular ${
                        !p.alive ? 'text-[var(--dim)]' : p.hp <= 35 ? 'text-[var(--kill)]' : 'text-[var(--text)]'
                      }`}
                    >
                      {p.alive ? p.hp : '×'}
                    </span>
                    <span className={`truncate font-semibold ${p.alive ? 'text-[var(--text)]' : 'line-through text-[var(--dim)]'}`}>
                      {p.name}
                    </span>
                    {p.killsNow > 0 ? (
                      <span className="rounded bg-[var(--text)]/10 px-1 py-0.5 mono text-xs font-bold text-[var(--text)]">
                        {p.killsNow}K
                      </span>
                    ) : null}
                  </div>
                  <div className="flex shrink-0 items-center gap-1.5 mono tabular text-[var(--muted)]">
                    {p.has_defuser && side === 'CT' ? (
                      <span className="rounded bg-[#dceaf7] px-1 text-xs font-semibold text-[var(--ct)]" title={lang === 'zh' ? '拆弹器' : 'Kit'}>
                        {lang === 'zh' ? '钳' : 'K'}
                      </span>
                    ) : null}
                    {p.armor > 0 ? (
                      <span className="text-xs text-[var(--dim)]" title={lang === 'zh' ? '护甲/头盔' : 'Armor/Helmet'}>
                        {p.has_helmet ? (lang === 'zh' ? '头甲' : 'H+A') : lang === 'zh' ? '半甲' : 'A'}
                      </span>
                    ) : null}
                    {p.cash_after_buy >= 0 && p.equip_value > 0 ? (
                      <span className="text-xs text-[var(--dim)]">{fmtMoney(p.cash_after_buy)}</span>
                    ) : null}
                  </div>
                </div>

                {/* Second sub-row: primary weapon + live remaining grenades */}
                <div className="relative mt-1 flex items-center justify-between gap-2 pl-8">
                  <span className="truncate text-xs text-[var(--muted)]">
                    {p.primary_weapon || (lang === 'zh' ? '—' : '—')}
                  </span>
                  <div className="flex shrink-0 items-center gap-1">
                    {p.remaining.map((g, gi) => {
                      const info = GREN_DOT[g] ?? { color: '#999', short: g[0]?.toUpperCase() || '?' };
                      return (
                        <span
                          key={`${g}-${gi}`}
                          className="inline-flex h-4 min-w-4 items-center justify-center rounded px-1 text-[11px] font-bold text-[#fffdf8]"
                          style={{ background: info.color }}
                        >
                          {lang === 'zh' ? info.short : g[0]?.toUpperCase()}
                        </span>
                      );
                    })}
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      </div>
    );
  };

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[var(--border)] pb-3">
        <div className="flex items-center gap-3">
          <button
            type="button"
            onClick={onClose}
            className="inline-flex h-9 items-center gap-1.5 rounded-md border border-[var(--border-strong)] bg-[var(--surface)] px-3 text-sm font-medium text-[var(--text)] hover:bg-[var(--surface-2)]"
          >
            <ArrowLeft size={15} />
            {lang === 'zh' ? '返回' : 'Back'}
          </button>
          <div>
            <div className="text-base font-semibold text-[var(--text)]">{context.title}</div>
            <div className="text-xs text-[var(--muted)]">{context.subtitle}</div>
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-2 text-xs">
          <span className="rounded bg-[var(--surface-3)] px-2.5 py-1 font-medium text-[var(--text)]">
            {phaseLabel}
          </span>
          {replay ? (
            <span className="mono tabular text-[var(--muted)]">
              R{replay.round} · {replay.winner} {lang === 'zh' ? '胜' : 'win'}
            </span>
          ) : null}
        </div>
      </div>

      {error ? (
        <div className="rounded-md border border-[var(--kill)]/40 bg-[#fbeae9] px-4 py-3 text-sm text-[var(--kill)]">
          {error}
        </div>
      ) : !replay ? (
        <div className="py-16 text-center text-sm text-[var(--muted)]">
          {lang === 'zh' ? '正在加载 4 Hz 回放与全员血量/装备…' : 'Loading 4 Hz replay & live HUD…'}
        </div>
      ) : (
        <div className="space-y-3">
          {/* Compact broadcast top strip: T alive | Live Clock / C4 | CT alive */}
          <div className="mx-auto flex max-w-[1040px] items-center justify-between gap-4 rounded-lg border border-[var(--border)] bg-[var(--surface)] px-4 py-2">
            <div className="flex items-center gap-2.5 min-w-0">
              <span className="h-2.5 w-2.5 shrink-0 rounded-full bg-[var(--t)]" />
              <span className="truncate text-sm font-bold text-[var(--text)]">{liveTeams.tTeam}</span>
              <span className="mono rounded bg-[#fbf0e4] px-2 py-0.5 text-sm font-bold tabular text-[var(--t)]">
                {liveTeams.tAlive}
              </span>
            </div>

            <div className="flex items-center gap-2">
              <span
                className={`mono rounded-md px-3 py-1 text-base font-bold tabular ${
                  clockInfo.isBomb
                    ? 'bg-[#fbeae9] text-[var(--kill)] border border-[var(--kill)]/40'
                    : 'bg-[var(--text)] text-[var(--surface)]'
                }`}
              >
                {clockInfo.label}
                {clockInfo.isBomb && clockInfo.site ? ` · ${clockInfo.site}` : ''}
              </span>
            </div>

            <div className="flex items-center gap-2.5 min-w-0">
              <span className="mono rounded bg-[#e6eff7] px-2 py-0.5 text-sm font-bold tabular text-[var(--ct)]">
                {liveTeams.ctAlive}
              </span>
              <span className="truncate text-sm font-bold text-[var(--text)]">{liveTeams.ctTeam}</span>
              <span className="h-2.5 w-2.5 shrink-0 rounded-full bg-[var(--ct)]" />
            </div>
          </div>

          {/* Main Broadcast Grid: Radar + Live T/CT HP Rosters */}
          <div className="grid grid-cols-1 gap-4 md:grid-cols-[minmax(0,1fr)_320px] xl:grid-cols-[270px_minmax(0,1fr)_270px]">
            {/* Wide screens: T roster on left */}
            <div className="hidden xl:block">
              {renderRosterCard('T', liveTeams.tTeam, liveTeams.tRows)}
            </div>

            {/* Center: Radar with radial HP arcs + scrubber */}
            <div className="space-y-3">
              <RadarCanvas
                replay={replay}
                time={time}
                lang={lang}
                showTrails={showTrails}
                showKills={showKills}
                showUtility={showUtility}
                showNames={showNames}
              />

              {/* Dual-tone scrubber */}
              <div className="space-y-2.5 rounded-md border border-[var(--border)] bg-[var(--surface)] px-4 py-3">
                <div className="relative flex h-6 items-center">
                  <div className="absolute inset-x-0 h-2 rounded-full bg-[var(--surface-3)]" />
                  <div
                    className="absolute h-2 rounded-l-full bg-[var(--accent)]/40"
                    style={{ left: `${preStartPct}%`, width: `${Math.max(1, gapStartPct - preStartPct)}%` }}
                    title={lang === 'zh' ? '前置观察窗 [t-28s, t-8s)' : 'Tell window [t-28s, t-8s)'}
                  />
                  <div
                    className="absolute h-2 rounded-r-full bg-[#d9b282]/45"
                    style={{ left: `${gapStartPct}%`, width: `${Math.max(0.5, anchorPct - gapStartPct)}%` }}
                    title={lang === 'zh' ? '防泄露隔离区 [t-8s, t)' : 'Exclusion gap [t-8s, t)'}
                  />
                  <div
                    className="absolute bottom-0 top-0 w-0.5 bg-[var(--t)]"
                    style={{ left: `${anchorPct}%` }}
                  />
                  <input
                    type="range"
                    min={0}
                    max={replay.maximum}
                    step={0.1}
                    value={time}
                    onChange={(e) => setTime(Number(e.target.value))}
                    className="relative z-10 w-full cursor-pointer accent-[var(--accent)]"
                  />
                </div>

                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      onClick={() => setPlaying((p) => !p)}
                      className="inline-flex h-8 w-20 items-center justify-center gap-1 rounded-md bg-[var(--accent)] text-sm font-medium text-[#fffdf8] hover:opacity-90"
                    >
                      {playing ? <Pause size={14} /> : <Play size={14} />}
                      {playing ? (lang === 'zh' ? '暂停' : 'Pause') : lang === 'zh' ? '播放' : 'Play'}
                    </button>
                    <button
                      type="button"
                      onClick={() => setTime(Math.max(0, context.anchorSecond - 28))}
                      className="inline-flex h-8 items-center gap-1 rounded-md border border-[var(--border-strong)] bg-[var(--surface-2)] px-2.5 text-xs font-medium text-[var(--text)] hover:bg-[var(--surface-3)]"
                    >
                      <RotateCcw size={13} />
                      t-28s
                    </button>
                    <button
                      type="button"
                      onClick={() => setTime(context.anchorSecond)}
                      className="inline-flex h-8 items-center rounded-md border border-[var(--t)]/50 bg-[#fbf1e6] px-2.5 text-xs font-medium text-[var(--t)] hover:bg-[#f6e3cf]"
                    >
                      {lang === 'zh' ? '跳到锚点' : 'Jump Anchor'}
                    </button>
                    <span className="mono ml-1 text-sm font-semibold tabular text-[var(--text)]">
                      {fmtSec(time)} / {fmtSec(replay.maximum)}
                    </span>
                  </div>

                  <div className="flex flex-wrap items-center gap-1.5 text-xs">
                    {[0.5, 1, 2].map((sp) => (
                      <button
                        key={sp}
                        type="button"
                        onClick={() => setSpeed(sp)}
                        className={`h-7 rounded px-2 font-medium tabular ${
                          speed === sp
                            ? 'bg-[var(--text)] text-[var(--surface)]'
                            : 'bg-[var(--surface-2)] text-[var(--muted)] hover:text-[var(--text)]'
                        }`}
                      >
                        {sp}×
                      </button>
                    ))}
                    {[
                      { k: 'util', v: showUtility, set: setShowUtility, zh: '道具', en: 'Util' },
                      { k: 'trails', v: showTrails, set: setShowTrails, zh: '轨迹', en: 'Trails' },
                      { k: 'kills', v: showKills, set: setShowKills, zh: '击杀', en: 'Kills' },
                      { k: 'names', v: showNames, set: setShowNames, zh: '名字/血量', en: 'Names/HP' },
                    ].map((item) => (
                      <button
                        key={item.k}
                        type="button"
                        onClick={() => item.set((prev) => !prev)}
                        className={`h-7 rounded border px-2 font-medium ${
                          item.v
                            ? 'border-[var(--accent)]/40 bg-[var(--accent-soft)] text-[var(--accent)]'
                            : 'border-[var(--border)] bg-[var(--surface)] text-[var(--dim)]'
                        }`}
                      >
                        {lang === 'zh' ? item.zh : item.en}
                      </button>
                    ))}
                  </div>
                </div>
              </div>
            </div>

            {/* Right column: CT roster (and T roster stacked here on medium screens) */}
            <div className="space-y-3">
              <div className="xl:hidden">
                {renderRosterCard('T', liveTeams.tTeam, liveTeams.tRows)}
              </div>
              {renderRosterCard('CT', liveTeams.ctTeam, liveTeams.ctRows)}
            </div>
          </div>

          {/* Horizontal event log strip underneath */}
          <div className="rounded-lg border border-[var(--border)] bg-[var(--surface)] p-3">
            <div className="mb-2 flex items-center justify-between border-b border-[var(--border)] pb-1.5 text-xs">
              <span className="font-semibold text-[var(--text)]">
                {lang === 'zh' ? '窗口内道具与击杀时间线（点击跳转）' : 'Window Utility & Kills (click to jump)'}
              </span>
              <span className="mono tabular text-[var(--muted)]">{roundEvents.length}</span>
            </div>
            <div className="flex max-h-40 flex-wrap gap-1.5 overflow-y-auto">
              {roundEvents.map((ev, idx) => {
                const isPre = ev.t >= context.anchorSecond - 28 && ev.t < context.anchorSecond - 8;
                const isGap = ev.t >= context.anchorSecond - 8 && ev.t < context.anchorSecond;
                return (
                  <button
                    key={`${ev.t}-${idx}`}
                    type="button"
                    onClick={() => setTime(ev.t)}
                    className={`inline-flex items-center gap-1.5 rounded border px-2 py-1 text-xs transition-colors hover:bg-[var(--surface-2)] ${
                      ev.t <= time ? 'border-[var(--border-strong)] text-[var(--text)]' : 'border-[var(--border)] text-[var(--muted)]'
                    }`}
                  >
                    <span className="mono font-semibold tabular text-[var(--dim)]">{ev.t.toFixed(1)}s</span>
                    <span
                      className={`h-2 w-2 shrink-0 rounded-full ${
                        ev.kind === 'kill'
                          ? 'bg-[var(--kill)]'
                          : ev.kind === 'smoke'
                          ? 'bg-[#8d99a6]'
                          : ev.kind === 'molotov'
                          ? 'bg-[var(--t)]'
                          : 'bg-[#d4a92a]'
                      }`}
                    />
                    <span>{ev.text}</span>
                    {isPre ? (
                      <span className="font-medium text-[var(--accent)]">{lang === 'zh' ? '前置' : 'Pre'}</span>
                    ) : isGap ? (
                      <span className="text-[#9c5a18]">{lang === 'zh' ? '隔离' : 'Gap'}</span>
                    ) : null}
                  </button>
                );
              })}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
