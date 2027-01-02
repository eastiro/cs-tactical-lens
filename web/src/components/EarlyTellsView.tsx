import { useEffect, useMemo, useState } from 'react';
import { AlertTriangle, CheckCircle2, Play, ShieldCheck, XCircle } from 'lucide-react';
import { fetchDust2Tells, fetchDust2TellVisual } from '../api_dust2';
import type { Lang, ReplayOpenContext, TellCategory, TellFateRates, TellsResponse, TellVisualResponse } from '../types_dust2';
import TellMapCanvas from './TellMapCanvas';

interface Props {
  lang: Lang;
  onOpenReplay: (ctx: ReplayOpenContext) => void;
}

const CAT_META: Record<Exclude<TellCategory, 'all'>, { zh: string; en: string; cls: string }> = {
  utility: { zh: '前置道具', en: 'Opener Util', cls: 'bg-[#e6eff7] text-[var(--ct)]' },
  positioning: { zh: '前置站位', en: 'Staging', cls: 'bg-[#fbf0e4] text-[var(--t)]' },
  combo: { zh: '组合习惯', en: 'Combo', cls: 'bg-[var(--accent-soft)] text-[var(--accent)]' },
  context: { zh: '局势背景', en: 'Context', cls: 'bg-[var(--surface-3)] text-[var(--muted)]' },
};

const FATE_COLORS = {
  a_soon: '#d4822a', // warm amber -> utility execute A
  dry_hit_a: '#ecc498', // soft apricot -> slow lurk / dry hit A
  b_soon: '#4b89c4', // slate blue -> utility execute B
  dry_hit_b: '#a8c8e6', // soft sky -> slow lurk / dry hit B
  later_exec: '#9e9285', // warm taupe -> later utility execute (>28s)
  default_end: '#d6cfc5', // muted stone -> default stopped / fight ended outside site
  save_time: '#eee9e1', // pale sand -> save / time ran out
};

function FateBar({ rates, compact = false }: { rates?: TellFateRates; compact?: boolean }) {
  if (!rates) return null;
  const segments: { k: keyof TellFateRates; pct: number; color: string; label: string }[] = [
    { k: 'a_soon', pct: rates.a_soon * 100, color: FATE_COLORS.a_soon, label: `道具爆A ${(rates.a_soon * 100).toFixed(1)}%` },
    { k: 'dry_hit_a', pct: rates.dry_hit_a * 100, color: FATE_COLORS.dry_hit_a, label: `慢摸/干拉A ${(rates.dry_hit_a * 100).toFixed(1)}%` },
    { k: 'b_soon', pct: rates.b_soon * 100, color: FATE_COLORS.b_soon, label: `道具爆B ${(rates.b_soon * 100).toFixed(1)}%` },
    { k: 'dry_hit_b', pct: rates.dry_hit_b * 100, color: FATE_COLORS.dry_hit_b, label: `慢摸/干拉B ${(rates.dry_hit_b * 100).toFixed(1)}%` },
    { k: 'later_exec', pct: rates.later_exec * 100, color: FATE_COLORS.later_exec, label: `28s后爆弹 ${(rates.later_exec * 100).toFixed(1)}%` },
    { k: 'default_end', pct: rates.default_end * 100, color: FATE_COLORS.default_end, label: `默认交火结束 ${(rates.default_end * 100).toFixed(1)}%` },
    { k: 'save_time', pct: rates.save_time * 100, color: FATE_COLORS.save_time, label: `保枪/超时 ${(rates.save_time * 100).toFixed(1)}%` },
  ];
  return (
    <div
      className={`flex w-full overflow-hidden rounded-full ${compact ? 'h-2' : 'h-3'}`}
      title={segments.map((s) => s.label).join(' · ')}
    >
      {segments.map((s) =>
        s.pct > 0 ? (
          <div key={s.k} style={{ width: `${s.pct}%`, background: s.color }} />
        ) : null
      )}
    </div>
  );
}

export default function EarlyTellsView({ lang, onOpenReplay }: Props) {
  const [team, setTeam] = useState('__ALL__');
  const [target, setTarget] = useState('SITE_B');
  const [category, setCategory] = useState<TellCategory>('all');
  const [viewMode, setViewMode] = useState<'ab' | 'fate'>('ab');
  const [showDefaults, setShowDefaults] = useState(false);
  const [data, setData] = useState<TellsResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [selectedFeat, setSelectedFeat] = useState('');
  const [mapMode, setMapMode] = useState<'tp' | 'fp'>('tp');
  const [visual, setVisual] = useState<TellVisualResponse | null>(null);
  const [visualLoading, setVisualLoading] = useState(false);

  useEffect(() => {
    let alive = true;
    setLoading(true);
    fetchDust2Tells(target, team)
      .then((res) => {
        if (!alive) return;
        setData(res);
        if (res.selected.id !== target) {
          setTarget(res.selected.id);
        }
        setSelectedFeat((prev) =>
          res.selected.tells.some((t) => t.feature === prev) ? prev : res.selected.tells[0]?.feature ?? ''
        );
      })
      .finally(() => {
        if (alive) setLoading(false);
      });
    return () => {
      alive = false;
    };
  }, [target, team]);

  const sel = data?.selected;
  const isTargetB = target.startsWith('SITE_B') || target.startsWith('B_');

  const routineHiddenCount = useMemo(() => {
    if (!sel) return 0;
    return sel.tells.filter((t) => t.is_routine_default).length;
  }, [sel]);

  const filteredTells = useMemo(() => {
    if (!sel) return [];
    let rows = sel.tells;
    if (!showDefaults && category !== 'context') {
      rows = rows.filter((t) => !t.is_routine_default);
    }
    if (category !== 'all') {
      rows = rows.filter((t) => t.category === category);
    }
    if (viewMode === 'ab') {
      // Sort by how strongly the conditional A:B execute split skews toward the selected site
      return [...rows].sort((a, b) => {
        const aExec = a.ab_split?.n_exec ?? 0;
        const bExec = b.ab_split?.n_exec ?? 0;
        const aEnough = aExec >= 8 ? 1 : 0;
        const bEnough = bExec >= 8 ? 1 : 0;
        if (aEnough !== bEnough) return bEnough - aEnough;
        const aRate = isTargetB ? a.ab_split?.b_rate ?? 0 : a.ab_split?.a_rate ?? 0;
        const bRate = isTargetB ? b.ab_split?.b_rate ?? 0 : b.ab_split?.a_rate ?? 0;
        if (Math.abs(bRate - aRate) > 0.005) return bRate - aRate;
        return bExec - aExec;
      });
    }
    return rows;
  }, [sel, category, showDefaults, viewMode, isTargetB]);

  const activeTell = useMemo(
    () => filteredTells.find((t) => t.feature === selectedFeat) ?? filteredTells[0] ?? null,
    [filteredTells, selectedFeat]
  );

  useEffect(() => {
    if (!activeTell || !sel) {
      setVisual(null);
      return;
    }
    let alive = true;
    setVisualLoading(true);
    fetchDust2TellVisual(sel.id, activeTell.feature, team)
      .then((res) => {
        if (alive) setVisual(res);
      })
      .catch(() => {
        if (alive) setVisual(null);
      })
      .finally(() => {
        if (alive) setVisualLoading(false);
      });
    return () => {
      alive = false;
    };
  }, [activeTell, sel, team]);

  const policy = data?.audit_policy;
  const abBase = data?.ab_baseline ?? { a_rate: 0.59, b_rate: 0.41, n_exec: 0 };

  const plainTakeaway = useMemo(() => {
    if (!activeTell || !sel) return '';
    const fr = activeTell.fate_rates;
    const ab = activeTell.ab_split;
    if (lang === 'zh') {
      if (fr && ab) {
        const drySum = (fr.dry_hit_a + fr.dry_hit_b) * 100;
        const stopSum = fr.default_end * 100;
        const saveSum = fr.save_time * 100;
        const abText =
          ab.n_exec >= 8
            ? `真道具爆弹的 ${ab.n_exec} 次里，${Math.round(ab.a_rate * 100)}% 打 A、${Math.round(ab.b_rate * 100)}% 打 B（平时 ${Math.round(abBase.a_rate * 100)} : ${Math.round(abBase.b_rate * 100)}）。`
            : `8–28s 内道具爆弹仅 ${ab.n_exec} 次，样本偏少。`;
        return `${abText} 其余触发里：${drySum.toFixed(1)}% 是慢摸/干拉进点（无成套烟火）、${(fr.later_exec * 100).toFixed(1)}% 是 28s 后再爆弹、${stopSum.toFixed(1)}% 在默认阶段交火结束、${saveSum.toFixed(1)}% 保枪或超时。`;
      }
      return `共触发 ${activeTell.triggered} 次，命中 ${activeTell.tp} 次、未命中 ${activeTell.fp} 次（${activeTell.lift.toFixed(2)}× 提升）。`;
    }
    if (fr && ab) {
      return `When executes happen (n=${ab.n_exec}): ${Math.round(ab.a_rate * 100)}% A vs ${Math.round(ab.b_rate * 100)}% B. Remaining: ${((fr.dry_hit_a + fr.dry_hit_b) * 100).toFixed(1)}% dry/lurk site hits, ${(fr.later_exec * 100).toFixed(1)}% later execute, ${(fr.default_end * 100).toFixed(1)}% stopped in default, ${(fr.save_time * 100).toFixed(1)}% save/time.`;
    }
    return `Observed ${activeTell.triggered}×: ${activeTell.tp} TP / ${activeTell.fp} FP (${activeTell.lift.toFixed(2)}× lift).`;
  }, [activeTell, sel, abBase, lang]);

  return (
    <div className="space-y-4">
      {/* Team + Target selector */}
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[var(--border)] pb-3">
        <div className="flex flex-wrap items-center gap-2">
          <label className="flex items-center gap-1.5 text-sm text-[var(--muted)]">
            <span>{lang === 'zh' ? '战队' : 'Team'}</span>
            <select
              value={team}
              onChange={(e) => setTeam(e.target.value)}
              className="h-9 px-2.5 font-medium text-[var(--text)]"
            >
              <option value="__ALL__">
                {lang === 'zh' ? '全图合并（基准）' : 'All teams (baseline)'}
              </option>
              {(data?.available_teams ?? []).map((tm) => (
                <option key={tm.team} value={tm.team}>
                  {tm.team} ({tm.n_matches}
                  {lang === 'zh' ? '场' : 'm'})
                </option>
              ))}
            </select>
          </label>

          <div className="flex flex-wrap items-center gap-1.5">
            {(data?.available_targets ?? []).map((t) => {
              const active = target === t.id;
              return (
                <button
                  key={t.id}
                  type="button"
                  onClick={() => setTarget(t.id)}
                  className={`h-9 rounded-md px-3 text-sm font-medium transition-colors ${
                    active
                      ? 'bg-[var(--text)] text-[var(--surface)]'
                      : 'border border-[var(--border)] bg-[var(--surface)] text-[var(--muted)] hover:bg-[var(--surface-2)] hover:text-[var(--text)]'
                  }`}
                >
                  {lang === 'zh' ? t.label_zh : t.label_en}
                  <span className="ml-1.5 mono text-xs opacity-75">{t.n_positives}</span>
                </button>
              );
            })}
          </div>
        </div>
      </div>

      {/* Mode switch + Anti-leakage compact strip */}
      <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-[var(--border)] bg-[var(--surface-2)] px-3.5 py-2 text-xs text-[var(--muted)]">
        <div className="flex flex-wrap items-center gap-2">
          <ShieldCheck size={15} className="shrink-0 text-[var(--accent)]" />
          <span className="font-semibold text-[var(--text)]">
            {lang === 'zh'
              ? `防泄露窗 [t-28s, t-8s) · 提前 ${policy?.lead_gap_seconds ?? 8}s`
              : `Anti-leakage [t-28s, t-8s) · ${policy?.lead_gap_seconds ?? 8}s gap`}
          </span>
          <span>
            {lang === 'zh'
              ? '已剔除包点闪 / B洞烟 / B门烟 / 沙袋火 / 蓝车火等近点执行道具'
              : 'Excludes site flashes, B tunnel/doors smokes, sandbox & car mollies'}
          </span>
        </div>

        <div className="flex overflow-hidden rounded-md border border-[var(--border-strong)] bg-[var(--surface)]">
          <button
            type="button"
            onClick={() => setViewMode('ab')}
            className={`h-7 px-2.5 text-xs font-medium transition-colors ${
              viewMode === 'ab'
                ? 'bg-[var(--accent)] text-[#fffdf8]'
                : 'text-[var(--muted)] hover:text-[var(--text)]'
            }`}
          >
            {lang === 'zh' ? '真爆弹去向 A : B' : 'If Execute: A vs B'}
          </button>
          <button
            type="button"
            onClick={() => setViewMode('fate')}
            className={`h-7 px-2.5 text-xs font-medium transition-colors ${
              viewMode === 'fate'
                ? 'bg-[var(--text)] text-[var(--surface)]'
                : 'text-[var(--muted)] hover:text-[var(--text)]'
            }`}
          >
            {lang === 'zh' ? '全部触发 100% 去向' : 'All Triggers (100%)'}
          </button>
        </div>
      </div>

      {loading || !sel ? (
        <div className="py-14 text-center text-sm text-[var(--muted)]">
          {lang === 'zh' ? '正在计算后续去向与地图分布…' : 'Computing outcome breakdowns…'}
        </div>
      ) : (
        <>
          {/* Flat 4-stat strip reflecting the mode clearly */}
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            <div className="rounded-lg border border-[var(--border)] bg-[var(--surface)] px-4 py-3">
              <div className="text-xs text-[var(--muted)]">
                {lang === 'zh' ? '爆弹 A : B 平时比例' : 'Base A : B execute split'}
              </div>
              <div className="mt-1 mono text-2xl font-bold tabular text-[var(--text)]">
                {Math.round(abBase.a_rate * 100)} : {Math.round(abBase.b_rate * 100)}
              </div>
              <div className="mt-0.5 text-xs text-[var(--dim)]">
                {abBase.n_exec} {lang === 'zh' ? `次真爆弹 (${data.n_matches} 场)` : `executes (${data.n_matches}m)`}
              </div>
            </div>

            <div className="rounded-lg border border-[var(--border)] bg-[var(--surface)] px-4 py-3">
              <div className="text-xs text-[var(--muted)]">
                {lang === 'zh' ? '本页目标真爆弹数' : 'Target executes'}
              </div>
              <div className="mt-1 mono text-2xl font-bold tabular text-[var(--text)]">{sel.n_positives}</div>
              <div className="mt-0.5 text-xs text-[var(--dim)]">
                {lang === 'zh' ? '占全窗口比例' : 'Raw base rate'} {(sel.baseline * 100).toFixed(1)}%
              </div>
            </div>

            <div className="rounded-lg border border-[var(--border)] bg-[var(--surface)] px-4 py-3">
              <div className="text-xs text-[var(--muted)]">
                {lang === 'zh' ? '慢摸 / 干拉进点占比' : 'Dry / lurk site hits'}
              </div>
              <div className="mt-1 mono text-2xl font-bold tabular text-[var(--text)]">
                {Math.round(((data.overall_fate_rates?.dry_hit_a ?? 0) + (data.overall_fate_rates?.dry_hit_b ?? 0)) * 100)}%
              </div>
              <div className="mt-0.5 text-xs text-[var(--dim)]">
                A {Math.round((data.overall_fate_rates?.dry_hit_a ?? 0) * 100)}% / B{' '}
                {Math.round((data.overall_fate_rates?.dry_hit_b ?? 0) * 100)}%（{lang === 'zh' ? '无成套烟火' : 'no full burst'}）
              </div>
            </div>

            <div className="rounded-lg border border-[var(--border)] bg-[var(--surface)] px-4 py-3">
              <div className="text-xs text-[var(--muted)]">
                {lang === 'zh' ? '其余窗口真实去向' : 'Default stop / save'}
              </div>
              <div className="mt-1 mono text-2xl font-bold tabular text-[var(--text)]">
                {Math.round((data.overall_fate_rates?.default_end ?? 0) * 100)}% /{' '}
                {Math.round((data.overall_fate_rates?.save_time ?? 0) * 100)}%
              </div>
              <div className="mt-0.5 text-xs text-[var(--dim)]">
                {lang === 'zh' ? '控图被断·拼枪 / 保枪超时' : 'Default fight / save-time'}
              </div>
            </div>
          </div>

          {/* Color legend + Routine default filter */}
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap items-center gap-1.5">
              {(
                [
                  { id: 'all', zh: '全部信号', en: 'All' },
                  { id: 'utility', zh: '仅前置道具（实战可观测）', en: 'Opener utility' },
                  { id: 'positioning', zh: '前置站位（复盘视角）', en: 'Staging' },
                  { id: 'combo', zh: '组合习惯', en: 'Combos' },
                  { id: 'context', zh: '局势背景', en: 'Context' },
                ] as { id: TellCategory; zh: string; en: string }[]
              ).map((c) => (
                <button
                  key={c.id}
                  type="button"
                  onClick={() => setCategory(c.id)}
                  className={`h-8 rounded-md px-3 text-xs font-medium transition-colors ${
                    category === c.id
                      ? 'border border-[var(--accent)]/40 bg-[var(--accent-soft)] text-[var(--accent)]'
                      : 'border border-[var(--border)] bg-[var(--surface)] text-[var(--muted)] hover:text-[var(--text)]'
                  }`}
                >
                  {lang === 'zh' ? c.zh : c.en}
                </button>
              ))}

              {category !== 'context' && routineHiddenCount > 0 ? (
                <button
                  type="button"
                  onClick={() => setShowDefaults((v) => !v)}
                  className={`h-8 rounded-md border px-2.5 text-xs font-medium transition-colors ${
                    showDefaults
                      ? 'border-[var(--border-strong)] bg-[var(--surface-3)] text-[var(--text)]'
                      : 'border-dashed border-[var(--border-strong)] bg-[var(--surface)] text-[var(--dim)] hover:text-[var(--text)]'
                  }`}
                >
                  {showDefaults
                    ? lang === 'zh'
                      ? `已显示高频默认 (${routineHiddenCount})`
                      : `Showing defaults (${routineHiddenCount})`
                    : lang === 'zh'
                    ? `已折叠高频默认 (${routineHiddenCount} 条，出现≥35%)`
                    : `Defaults hidden (${routineHiddenCount}, ≥35% freq)`}
                </button>
              ) : null}
            </div>

            <div className="flex flex-wrap items-center gap-2.5 text-xs text-[var(--muted)]">
              <span className="inline-flex items-center gap-1">
                <span className="h-2.5 w-2.5 rounded-sm" style={{ background: FATE_COLORS.a_soon }} />
                {lang === 'zh' ? '爆A' : 'Exec A'}
              </span>
              <span className="inline-flex items-center gap-1">
                <span className="h-2.5 w-2.5 rounded-sm" style={{ background: FATE_COLORS.dry_hit_a }} />
                {lang === 'zh' ? '摸A' : 'Dry A'}
              </span>
              <span className="inline-flex items-center gap-1">
                <span className="h-2.5 w-2.5 rounded-sm" style={{ background: FATE_COLORS.b_soon }} />
                {lang === 'zh' ? '爆B' : 'Exec B'}
              </span>
              <span className="inline-flex items-center gap-1">
                <span className="h-2.5 w-2.5 rounded-sm" style={{ background: FATE_COLORS.dry_hit_b }} />
                {lang === 'zh' ? '摸B' : 'Dry B'}
              </span>
              <span className="inline-flex items-center gap-1">
                <span className="h-2.5 w-2.5 rounded-sm" style={{ background: FATE_COLORS.later_exec }} />
                {lang === 'zh' ? '稍后爆弹' : 'Later'}
              </span>
              <span className="inline-flex items-center gap-1">
                <span className="h-2.5 w-2.5 rounded-sm" style={{ background: FATE_COLORS.default_end }} />
                {lang === 'zh' ? '控图交火' : 'Default'}
              </span>
              <span className="inline-flex items-center gap-1">
                <span className="h-2.5 w-2.5 rounded-sm" style={{ background: FATE_COLORS.save_time }} />
                {lang === 'zh' ? '保枪超时' : 'Save/Time'}
              </span>
            </div>
          </div>

          <div className="grid grid-cols-1 gap-4 md:grid-cols-[minmax(0,1fr)_390px] xl:grid-cols-[minmax(0,1fr)_440px]">
            {/* Ranked tells table */}
            <div className="overflow-x-auto rounded-lg border border-[var(--border)] bg-[var(--surface)]">
              <table className="w-full text-left text-sm">
                <thead className="border-b border-[var(--border)] bg-[var(--surface-2)] text-xs font-medium text-[var(--muted)]">
                  <tr>
                    <th className="whitespace-nowrap px-3.5 py-2.5">
                      {lang === 'zh' ? '有区分度的前置动作（前 8–28s）' : 'Selective tell (t-28..-8s)'}
                    </th>
                    <th className="whitespace-nowrap px-2 py-2.5 text-right">
                      {lang === 'zh' ? '真爆弹 A : B' : 'If Exec A:B'}
                    </th>
                    <th className="whitespace-nowrap px-3 py-2.5">
                      {lang === 'zh' ? '100% 后续去向' : '100% outcome'}
                    </th>
                    <th className="whitespace-nowrap px-2 py-2.5 text-right">
                      {lang === 'zh' ? '相对提升' : 'Lift'}
                    </th>
                    <th className="whitespace-nowrap px-3 py-2.5 text-right">
                      {lang === 'zh' ? '触发次数' : 'Triggers'}
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[var(--border)]">
                  {filteredTells.length === 0 ? (
                    <tr>
                      <td colSpan={5} className="px-4 py-10 text-center text-sm text-[var(--muted)]">
                        {lang === 'zh' ? '当前筛选下没有符合条件的前置动作（可点上方展开高频默认查看）。' : 'No selective signals match this filter.'}
                      </td>
                    </tr>
                  ) : (
                    filteredTells.map((row) => {
                      const active = activeTell?.feature === row.feature;
                      const cat = CAT_META[row.category];
                      const ab = row.ab_split;
                      return (
                        <tr
                          key={row.feature}
                          onClick={() => setSelectedFeat(row.feature)}
                          className={`cursor-pointer transition-colors ${
                            active ? 'bg-[var(--accent-soft)]' : 'hover:bg-[var(--surface-2)]'
                          }`}
                        >
                          <td className="px-3.5 py-2.5">
                            <div className="flex flex-wrap items-center gap-2">
                              <span className={`shrink-0 whitespace-nowrap rounded px-1.5 py-0.5 text-xs font-medium ${cat.cls}`}>
                                {lang === 'zh' ? cat.zh : cat.en}
                              </span>
                              <span className="font-medium text-[var(--text)]">
                                {lang === 'zh' ? row.label_zh : row.label_en}
                              </span>
                              {row.is_routine_default ? (
                                <span className="whitespace-nowrap rounded bg-[var(--surface-3)] px-1.5 py-0.5 text-xs text-[var(--muted)]">
                                  {lang === 'zh' ? '常见默认' : 'Default'}
                                </span>
                              ) : null}
                              {row.small_sample ? (
                                <span className="inline-flex items-center gap-1 whitespace-nowrap text-xs text-[#9c5a18]">
                                  <AlertTriangle size={12} />
                                  {lang === 'zh' ? '小样本' : 'Low n'}
                                </span>
                              ) : null}
                            </div>
                          </td>
                          <td className="whitespace-nowrap px-2 py-2.5 text-right mono text-xs tabular">
                            {ab && ab.n_exec >= 8 ? (
                              <span>
                                <span className={ab.a_rate >= 0.7 ? 'font-bold text-[#a86016]' : 'text-[var(--muted)]'}>
                                  {Math.round(ab.a_rate * 100)}
                                </span>
                                <span className="text-[var(--dim)]"> : </span>
                                <span className={ab.b_rate >= 0.65 ? 'font-bold text-[#2f6699]' : 'text-[var(--muted)]'}>
                                  {Math.round(ab.b_rate * 100)}
                                </span>
                              </span>
                            ) : (
                              <span className="text-[var(--dim)]">—</span>
                            )}
                          </td>
                          <td className="w-32 px-3 py-2.5">
                            <FateBar rates={row.fate_rates} compact />
                          </td>
                          <td className="px-2 py-2.5 text-right mono tabular">
                            <span
                              className={`font-bold ${
                                row.lift >= 2.2
                                  ? 'text-[var(--accent)]'
                                  : row.lift >= 1.35
                                  ? 'text-[var(--text)]'
                                  : 'text-[var(--dim)]'
                              }`}
                            >
                              {row.lift.toFixed(2)}×
                            </span>
                          </td>
                          <td className="px-3 py-2.5 text-right mono text-xs tabular whitespace-nowrap text-[var(--muted)]">
                            {row.triggered}
                            {row.freq_rate != null ? (
                              <span className="ml-1 text-[var(--dim)]">({Math.round(row.freq_rate * 100)}%)</span>
                            ) : null}
                          </td>
                        </tr>
                      );
                    })
                  )}
                </tbody>
              </table>
            </div>

            {/* Right: 100% fate breakdown + Live Dust2 map + TP/FP replay cards */}
            {activeTell ? (
              <div className="space-y-3 md:sticky md:top-16 md:self-start">
                <div className="space-y-2.5 rounded-lg border border-[var(--border)] bg-[var(--surface)] p-4">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className={`shrink-0 whitespace-nowrap rounded px-1.5 py-0.5 text-xs font-medium ${CAT_META[activeTell.category].cls}`}>
                      {lang === 'zh' ? CAT_META[activeTell.category].zh : CAT_META[activeTell.category].en}
                    </span>
                    <span className="text-base font-semibold text-[var(--text)]">
                      {lang === 'zh' ? activeTell.label_zh : activeTell.label_en}
                    </span>
                  </div>

                  {/* Full 100% Fate stacked bar with exact percentages */}
                  {activeTell.fate_rates ? (
                    <div className="space-y-1.5">
                      <FateBar rates={activeTell.fate_rates} />
                      <div className="grid grid-cols-2 gap-x-3 gap-y-1 text-xs tabular text-[var(--muted)]">
                        <span>
                          <span className="mr-1 inline-block h-2 w-2 rounded-sm" style={{ background: FATE_COLORS.a_soon }} />
                          道具爆 A：<strong className="text-[var(--text)]">{(activeTell.fate_rates.a_soon * 100).toFixed(1)}%</strong>
                        </span>
                        <span>
                          <span className="mr-1 inline-block h-2 w-2 rounded-sm" style={{ background: FATE_COLORS.dry_hit_a }} />
                          慢摸/干拉 A：<strong className="text-[var(--text)]">{(activeTell.fate_rates.dry_hit_a * 100).toFixed(1)}%</strong>
                        </span>
                        <span>
                          <span className="mr-1 inline-block h-2 w-2 rounded-sm" style={{ background: FATE_COLORS.b_soon }} />
                          道具爆 B：<strong className="text-[var(--text)]">{(activeTell.fate_rates.b_soon * 100).toFixed(1)}%</strong>
                        </span>
                        <span>
                          <span className="mr-1 inline-block h-2 w-2 rounded-sm" style={{ background: FATE_COLORS.dry_hit_b }} />
                          慢摸/干拉 B：<strong className="text-[var(--text)]">{(activeTell.fate_rates.dry_hit_b * 100).toFixed(1)}%</strong>
                        </span>
                        <span>
                          <span className="mr-1 inline-block h-2 w-2 rounded-sm" style={{ background: FATE_COLORS.later_exec }} />
                          28s后爆弹：<strong className="text-[var(--text)]">{(activeTell.fate_rates.later_exec * 100).toFixed(1)}%</strong>
                        </span>
                        <span>
                          <span className="mr-1 inline-block h-2 w-2 rounded-sm" style={{ background: FATE_COLORS.default_end }} />
                          控图交火结束：<strong className="text-[var(--text)]">{(activeTell.fate_rates.default_end * 100).toFixed(1)}%</strong>
                        </span>
                        <span>
                          <span className="mr-1 inline-block h-2 w-2 rounded-sm" style={{ background: FATE_COLORS.save_time }} />
                          保枪 / 超时：<strong className="text-[var(--text)]">{(activeTell.fate_rates.save_time * 100).toFixed(1)}%</strong>
                        </span>
                      </div>
                    </div>
                  ) : null}

                  <p className="text-xs leading-relaxed text-[var(--muted)]">{plainTakeaway}</p>
                </div>

                {/* Live Dust2 Radar Map */}
                <div className="space-y-2">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-semibold text-[var(--text)]">
                      {lang === 'zh' ? '地图示意：前 8–28s 真实站位与道具' : 'Map view: real t-28..-8s staging & util'}
                    </span>
                    <div className="flex overflow-hidden rounded-md border border-[var(--border-strong)] bg-[var(--surface)]">
                      <button
                        type="button"
                        onClick={() => setMapMode('tp')}
                        className={`h-7 px-2.5 text-xs font-medium transition-colors ${
                          mapMode === 'tp'
                            ? 'bg-[var(--accent)] text-[#fffdf8]'
                            : 'text-[var(--muted)] hover:bg-[var(--surface-2)]'
                        }`}
                      >
                        {lang === 'zh' ? `命中 TP (${activeTell.hit_examples.length})` : `TP (${activeTell.hit_examples.length})`}
                      </button>
                      <button
                        type="button"
                        onClick={() => setMapMode('fp')}
                        className={`h-7 px-2.5 text-xs font-medium transition-colors ${
                          mapMode === 'fp'
                            ? 'bg-[var(--kill)] text-[#fffdf8]'
                            : 'text-[var(--muted)] hover:bg-[var(--surface-2)]'
                        }`}
                      >
                        {lang === 'zh' ? `误报 FP (${activeTell.fp_examples.length})` : `FP (${activeTell.fp_examples.length})`}
                      </button>
                    </div>
                  </div>
                  <TellMapCanvas visual={visual} mode={mapMode} loading={visualLoading} lang={lang} />
                </div>

                {/* Hit / FP replay cards */}
                <div className="overflow-hidden rounded-lg border border-[var(--border)] bg-[var(--surface)]">
                  <div
                    className={`flex items-center gap-1.5 border-b border-[var(--border)] px-3 py-2 text-xs font-semibold ${
                      mapMode === 'tp'
                        ? 'bg-[var(--accent-soft)] text-[var(--accent)]'
                        : 'bg-[#fbeae9] text-[var(--kill)]'
                    }`}
                  >
                    {mapMode === 'tp' ? <CheckCircle2 size={14} /> : <XCircle size={14} />}
                    {mapMode === 'tp'
                      ? lang === 'zh'
                        ? '命中案例 TP（点击从 t-28s 回放）'
                        : 'Hit examples (TP, from t-28s)'
                      : lang === 'zh'
                      ? '未命中案例 FP（点击复盘去哪了）'
                      : 'Non-target examples (FP)'}
                  </div>
                  <div className="max-h-56 divide-y divide-[var(--border)] overflow-y-auto">
                    {(mapMode === 'tp' ? activeTell.hit_examples : activeTell.fp_examples).map((ex, i) => (
                      <div
                        key={`${mapMode}-${ex.match_key}-${ex.round}-${i}`}
                        className="flex items-center justify-between gap-2 px-3 py-2 text-xs"
                      >
                        <div className="min-w-0">
                          <div className="truncate font-semibold text-[var(--text)]">
                            {ex.team} vs {ex.opponent} · R{ex.round}
                          </div>
                          <div className="truncate text-[var(--muted)] tabular">
                            {ex.event.replace(' 2026', '')} · t={ex.t_anchor.toFixed(1)}s · {ex.actual}
                          </div>
                        </div>
                        <button
                          type="button"
                          onClick={() =>
                            onOpenReplay({
                              matchKey: ex.match_key,
                              round: ex.round,
                              startSecond: ex.replay_start,
                              anchorSecond: ex.t_anchor,
                              title: `[${mapMode === 'tp' ? '命中' : '未命中'}] ${ex.team} vs ${ex.opponent} · R${ex.round}`,
                              subtitle: `${lang === 'zh' ? activeTell.label_zh : activeTell.label_en} → ${ex.actual}`,
                            })
                          }
                          className={`inline-flex h-7 shrink-0 items-center gap-1 rounded border border-[var(--border-strong)] bg-[var(--surface)] px-2 text-xs font-medium text-[var(--text)] ${
                            mapMode === 'tp'
                              ? 'hover:border-[var(--accent)] hover:text-[var(--accent)]'
                              : 'hover:border-[var(--kill)] hover:text-[var(--kill)]'
                          }`}
                        >
                          <Play size={11} />
                          {lang === 'zh' ? '回放' : 'Replay'}
                        </button>
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            ) : null}
          </div>
        </>
      )}
    </div>
  );
}
