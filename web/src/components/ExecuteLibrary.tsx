import { useEffect, useMemo, useState } from 'react';
import { AlertTriangle, Layers, Play } from 'lucide-react';
import { fetchDust2Packages } from '../api_dust2';
import type {
  Dust2Package,
  Dust2Summary,
  Lang,
  PackageExampleRound,
  ReplayOpenContext,
} from '../types_dust2';
import PackageOverlayCanvas from './PackageOverlayCanvas';

interface Props {
  summary: Dust2Summary;
  lang: Lang;
  onOpenReplay: (ctx: ReplayOpenContext) => void;
}

const ECON_LABEL: Record<Lang, Record<string, string>> = {
  zh: {
    full_buy: '全起',
    half_force: '半起/强起',
    eco: 'Eco',
    pistol_or_eco: '手枪/纯Eco',
    unknown: '未知',
  },
  en: {
    full_buy: 'Full',
    half_force: 'Force/Half',
    eco: 'Eco',
    pistol_or_eco: 'Pistol/Eco',
    unknown: 'Unknown',
  },
};

export default function ExecuteLibrary({ summary, lang, onOpenReplay }: Props) {
  const [team, setTeam] = useState('__ALL__');
  const [site, setSite] = useState('all');
  const [packages, setPackages] = useState<Dust2Package[]>([]);
  const [availTeams, setAvailTeams] = useState<string[]>([]);
  const [loading, setLoading] = useState(true);
  const [selectedKey, setSelectedKey] = useState<string>('');
  const [activeVariantId, setActiveVariantId] = useState<string | null>(null);
  const [highlightRound, setHighlightRound] = useState<PackageExampleRound | null>(null);
  const [showFlashes, setShowFlashes] = useState(true);

  useEffect(() => {
    let alive = true;
    setLoading(true);
    fetchDust2Packages({ team, family: 'all', site })
      .then((res) => {
        if (!alive) return;
        setPackages(res.items);
        setAvailTeams(res.available_teams);
        setSelectedKey((prev) => (res.items.some((p) => p.key === prev) ? prev : res.items[0]?.key ?? ''));
        setActiveVariantId(null);
        setHighlightRound(null);
      })
      .finally(() => {
        if (alive) setLoading(false);
      });
    return () => {
      alive = false;
    };
  }, [team, site]);

  const execPackages = useMemo(() => packages.filter((p) => p.site === 'A' || p.site === 'B'), [packages]);
  const ctrlPackages = useMemo(() => packages.filter((p) => p.site === 'CTRL'), [packages]);

  const selectedPkg = useMemo(
    () => packages.find((p) => p.key === selectedKey) ?? packages[0] ?? null,
    [packages, selectedKey]
  );

  const visibleExamples = useMemo(() => {
    if (!selectedPkg) return [];
    if (!activeVariantId) return selectedPkg.examples;
    return selectedPkg.examples.filter((ex) => ex.variant_id === activeVariantId);
  }, [selectedPkg, activeVariantId]);

  const teamStatsMap = useMemo(() => {
    const m: Record<string, { matches: number; t_rounds: number }> = {};
    for (const t of summary.teams) m[t.team] = { matches: t.matches, t_rounds: t.t_rounds };
    return m;
  }, [summary.teams]);

  const handleSelectPkg = (pkg: Dust2Package) => {
    setSelectedKey(pkg.key);
    setActiveVariantId(null);
    setHighlightRound(null);
  };

  const renderArchetypeRow = (pkg: Dust2Package) => {
    const active = selectedPkg?.key === pkg.key;
    const isCtrl = pkg.site === 'CTRL';
    return (
      <button
        key={pkg.key}
        type="button"
        onClick={() => handleSelectPkg(pkg)}
        className={`w-full px-4 py-3.5 text-left transition-colors ${
          active ? 'bg-[var(--accent-soft)]' : 'hover:bg-[var(--surface-2)]'
        }`}
      >
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap items-center gap-2">
            <span
              className={`rounded px-2 py-0.5 text-xs font-semibold ${
                pkg.site === 'A'
                  ? 'bg-[#fbf0e4] text-[var(--t)]'
                  : pkg.site === 'B'
                  ? 'bg-[#e6eff7] text-[var(--ct)]'
                  : 'bg-[var(--surface-3)] text-[var(--muted)]'
              }`}
            >
              {pkg.site === 'A' ? 'A' : pkg.site === 'B' ? 'B' : lang === 'zh' ? '控图' : 'CTRL'}
            </span>
            <span className="text-base font-semibold text-[var(--text)]">
              {lang === 'zh' ? pkg.family_zh : pkg.family_en}
            </span>
            {pkg.small_sample ? (
              <span className="inline-flex items-center gap-1 text-xs text-[#9c5a18]">
                <AlertTriangle size={12} />
                {lang === 'zh' ? '小样本' : 'Low n'}
              </span>
            ) : null}
          </div>

          <div className="flex items-center gap-4 text-sm tabular">
            <div>
              <span className="font-bold text-[var(--text)]">{pkg.count}</span>
              <span className="ml-0.5 text-xs text-[var(--dim)]">/{pkg.match_count}m</span>
            </div>
            {!isCtrl ? (
              <div className="w-12 text-right text-[var(--text)]">{Math.round(pkg.plant_rate * 100)}%</div>
            ) : (
              <div className="w-12 text-right text-xs text-[var(--dim)]">—</div>
            )}
            <div className="w-12 text-right font-medium text-[var(--text)]">{Math.round(pkg.win_rate * 100)}%</div>
            <div className="mono w-10 text-right text-xs text-[var(--muted)]">{pkg.median_t.toFixed(0)}s</div>
          </div>
        </div>

        {/* Share bar & collapsed sub-variants preview */}
        <div className="mt-2 flex flex-wrap items-center justify-between gap-2 text-xs text-[var(--muted)] tabular">
          <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
            {!isCtrl ? (
              <span>
                {lang === 'zh' ? '占爆弹' : 'Share'} {Math.round(pkg.share_of_execs * 100)}%
                {team !== '__ALL__' ? (
                  <span className="ml-1 text-[var(--dim)]">
                    ({lang === 'zh' ? '全图' : 'map'} {Math.round(pkg.map_share_of_execs * 100)}%)
                  </span>
                ) : null}
              </span>
            ) : null}
            {!isCtrl && team !== '__ALL__' && (pkg.lift_vs_map >= 1.15 || pkg.lift_vs_map <= 0.85) ? (
              <span className={pkg.lift_vs_map >= 1.15 ? 'font-semibold text-[var(--accent)]' : 'text-[var(--muted)]'}>
                {pkg.lift_vs_map >= 1.15
                  ? lang === 'zh'
                    ? `偏好 ${pkg.lift_vs_map.toFixed(2)}×`
                    : `Favors ${pkg.lift_vs_map.toFixed(2)}×`
                  : lang === 'zh'
                  ? `偏少 ${pkg.lift_vs_map.toFixed(2)}×`
                  : `Less ${pkg.lift_vs_map.toFixed(2)}×`}
              </span>
            ) : null}
            {!isCtrl ? (
              <span>
                {lang === 'zh' ? '落实进攻' : 'Committed'} {pkg.committed_count}/{pkg.count}
              </span>
            ) : null}
            <span>
              {lang === 'zh' ? '均烟' : 'S'} {pkg.avg_smokes} / {lang === 'zh' ? '火' : 'M'} {pkg.avg_molotovs} /{' '}
              {lang === 'zh' ? '闪' : 'F'} {pkg.avg_flashes}
            </span>
          </div>
          <span className="text-[var(--dim)]">
            {pkg.variants.length} {lang === 'zh' ? '种常见变体' : 'sub-patterns'}
          </span>
        </div>

        {/* Inline proportional bar of top 3 sub-variants */}
        {pkg.variants.length > 0 ? (
          <div className="mt-2 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-[var(--muted)]">
            {pkg.variants.slice(0, 3).map((v) => (
              <span key={v.id} className="inline-flex items-center gap-1">
                <span className="h-1.5 w-1.5 rounded-full bg-[var(--border-strong)]" />
                <span>{lang === 'zh' ? v.label_zh : v.label_en}</span>
                <span className="mono text-[var(--dim)] tabular">
                  {v.count} ({Math.round(v.share * 100)}%)
                </span>
              </span>
            ))}
          </div>
        ) : null}
      </button>
    );
  };

  return (
    <div className="space-y-4">
      {/* Flat filter bar */}
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[var(--border)] pb-3">
        <div className="flex flex-wrap items-center gap-2.5">
          <label className="flex items-center gap-2 text-sm text-[var(--muted)]">
            <span>{lang === 'zh' ? '战队' : 'Team'}</span>
            <select
              value={team}
              onChange={(e) => setTeam(e.target.value)}
              className="h-9 px-2.5 font-medium text-[var(--text)]"
            >
              <option value="__ALL__">
                {lang === 'zh'
                  ? `全图合并 (${summary.match_count} 场)`
                  : `All teams (${summary.match_count} matches)`}
              </option>
              {availTeams.map((t) => {
                const st = teamStatsMap[t];
                return (
                  <option key={t} value={t}>
                    {t} {st ? `(${st.matches}${lang === 'zh' ? '场' : 'm'})` : ''}
                  </option>
                );
              })}
            </select>
          </label>

          <div className="flex overflow-hidden rounded-md border border-[var(--border-strong)] bg-[var(--surface)]">
            {[
              { id: 'all', zh: '全部大类', en: 'All' },
              { id: 'A', zh: 'A 区爆弹', en: 'A Site' },
              { id: 'B', zh: 'B 区爆弹', en: 'B Site' },
              { id: 'CTRL', zh: '控图 / 默认', en: 'Control' },
            ].map((s) => (
              <button
                key={s.id}
                type="button"
                onClick={() => setSite(s.id)}
                className={`h-9 px-3 text-sm font-medium transition-colors ${
                  site === s.id
                    ? 'bg-[var(--text)] text-[var(--surface)]'
                    : 'text-[var(--muted)] hover:bg-[var(--surface-2)] hover:text-[var(--text)]'
                }`}
              >
                {lang === 'zh' ? s.zh : s.en}
              </button>
            ))}
          </div>
        </div>

        <div className="text-xs text-[var(--muted)] tabular">
          {lang === 'zh'
            ? `已合并去重为 5 大包点爆弹类型（${summary.execute_burst_count} 次，落实 ${summary.committed_execute_count}）；另剥离抢 A 大控图 ${summary.long_ctrl_count} 次、默认控中 ${summary.mid_default_count} 次`
            : `5 non-overlapping site archetypes (${summary.execute_burst_count} bursts, ${summary.committed_execute_count} committed); ${summary.long_ctrl_count} Long takes & ${summary.mid_default_count} Mid defaults separated`}
        </div>
      </div>

      {loading ? (
        <div className="py-14 text-center text-sm text-[var(--muted)]">
          {lang === 'zh' ? '读取战术大类…' : 'Loading archetypes…'}
        </div>
      ) : packages.length === 0 ? (
        <div className="py-14 text-center text-sm text-[var(--muted)]">
          {lang === 'zh' ? '当前筛选下没有匹配的战术记录。' : 'No archetypes match these filters.'}
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-[minmax(0,1fr)_390px] xl:grid-cols-[minmax(0,1fr)_500px]">
          {/* Left: Clean non-overlapping archetypes */}
          <div className="space-y-4">
            {execPackages.length > 0 ? (
              <div className="space-y-2">
                <div className="flex items-center justify-between px-1 text-xs font-medium text-[var(--dim)]">
                  <span>{lang === 'zh' ? '包点爆弹类型（每回合事件仅归入一类，无重复）' : 'Site execute archetypes (mutually exclusive)'}</span>
                  <div className="flex items-center gap-4 tabular">
                    <span>{lang === 'zh' ? '次数/场' : 'Count'}</span>
                    <span className="w-12 text-right">{lang === 'zh' ? '下包%' : 'Plant%'}</span>
                    <span className="w-12 text-right">{lang === 'zh' ? '胜率%' : 'Win%'}</span>
                    <span className="w-10 text-right">{lang === 'zh' ? '中位' : 'Med'}</span>
                  </div>
                </div>
                <div className="divide-y divide-[var(--border)] overflow-hidden rounded-lg border border-[var(--border)] bg-[var(--surface)]">
                  {execPackages.map(renderArchetypeRow)}
                </div>
              </div>
            ) : null}

            {ctrlPackages.length > 0 ? (
              <div className="space-y-2">
                <div className="px-1 text-xs font-medium text-[var(--dim)]">
                  {lang === 'zh'
                    ? '已剥离的控图 / 默认探测（未进包点，不计入爆弹）'
                    : 'Separated map-control & default probes (not site executes)'}
                </div>
                <div className="divide-y divide-[var(--border)] overflow-hidden rounded-lg border border-[var(--border)] bg-[var(--surface)]">
                  {ctrlPackages.map(renderArchetypeRow)}
                </div>
              </div>
            ) : null}

            {/* Selected archetype variant breakdown table */}
            {selectedPkg ? (
              <div className="overflow-hidden rounded-lg border border-[var(--border)] bg-[var(--surface)]">
                <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--border)] bg-[var(--surface-2)] px-4 py-2.5">
                  <span className="text-sm font-semibold text-[var(--text)]">
                    {lang === 'zh'
                      ? `「${selectedPkg.family_zh}」内部常见变体（点击筛选右侧弧线与回放）`
                      : `Sub-patterns inside ${selectedPkg.family_en} (click to filter radar)`}
                  </span>
                  {activeVariantId ? (
                    <button
                      type="button"
                      onClick={() => setActiveVariantId(null)}
                      className="text-xs font-medium text-[var(--accent)] hover:underline"
                    >
                      {lang === 'zh' ? '显示全部变体' : 'Show all'}
                    </button>
                  ) : null}
                </div>
                <table className="w-full text-left text-sm">
                  <thead className="border-b border-[var(--border)] text-xs text-[var(--muted)]">
                    <tr>
                      <th className="px-4 py-2 font-medium">{lang === 'zh' ? '变体模式' : 'Variant'}</th>
                      <th className="px-2 py-2 text-right font-medium">{lang === 'zh' ? '次数/占比' : 'Count'}</th>
                      <th className="px-2 py-2 text-right font-medium">{lang === 'zh' ? '落实' : 'Comm'}</th>
                      <th className="px-2 py-2 text-right font-medium">{lang === 'zh' ? '胜率' : 'Win%'}</th>
                      <th className="px-4 py-2 text-right font-medium">{lang === 'zh' ? '中位' : 'Med'}</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[var(--border)]">
                    {selectedPkg.variants.map((v) => {
                      const active = activeVariantId === v.id;
                      return (
                        <tr
                          key={v.id}
                          onClick={() => {
                            setActiveVariantId(active ? null : v.id);
                            setHighlightRound(null);
                          }}
                          className={`cursor-pointer transition-colors ${
                            active ? 'bg-[var(--accent-soft)]' : 'hover:bg-[var(--surface-2)]'
                          }`}
                        >
                          <td className="px-4 py-2.5">
                            <div className="flex items-center gap-2">
                              <span className="font-medium text-[var(--text)]">
                                {lang === 'zh' ? v.label_zh : v.label_en}
                              </span>
                              {v.small_sample ? (
                                <span className="text-xs text-[#9c5a18]">{lang === 'zh' ? '小样本' : 'Low n'}</span>
                              ) : null}
                            </div>
                          </td>
                          <td className="px-2 py-2.5 text-right tabular">
                            <span className="font-semibold text-[var(--text)]">{v.count}</span>
                            <span className="ml-1 text-xs text-[var(--dim)]">{Math.round(v.share * 100)}%</span>
                          </td>
                          <td className="px-2 py-2.5 text-right tabular text-[var(--muted)]">{v.committed_count}</td>
                          <td className="px-2 py-2.5 text-right tabular text-[var(--text)]">
                            {Math.round(v.win_rate * 100)}%
                          </td>
                          <td className="mono px-4 py-2.5 text-right text-xs tabular text-[var(--muted)]">
                            {v.median_t.toFixed(0)}s
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>

                {selectedPkg.top_combos.length > 0 ? (
                  <div className="border-t border-[var(--border)] px-4 py-2.5">
                    <div className="mb-1.5 text-xs text-[var(--dim)]">
                      {lang === 'zh' ? '高频原始烟火组合（仅供细看具体落点）：' : 'Top raw signatures (reference):'}
                    </div>
                    <div className="flex flex-wrap gap-1.5">
                      {selectedPkg.top_combos.map((c) => (
                        <span
                          key={c.sig_id}
                          className="rounded border border-[var(--border)] bg-[var(--surface-2)] px-2 py-1 text-xs text-[var(--muted)]"
                        >
                          {lang === 'zh' ? c.sig_zh : c.sig_en}{' '}
                          <span className="mono font-semibold text-[var(--text)]">×{c.count}</span>
                        </span>
                      ))}
                    </div>
                  </div>
                ) : null}
              </div>
            ) : null}
          </div>

          {/* Right: Radar trajectory overlay + clickable hit rounds */}
          {selectedPkg ? (
            <div className="space-y-3 md:sticky md:top-16 md:self-start">
              <div className="flex items-center justify-between gap-2">
                <div className="min-w-0">
                  <div className="truncate text-base font-semibold text-[var(--text)]">
                    {lang === 'zh' ? selectedPkg.family_zh : selectedPkg.family_en}
                    {activeVariantId ? (
                      <span className="ml-2 text-xs font-normal text-[var(--accent)]">
                        {(() => {
                          const v = selectedPkg.variants.find((x) => x.id === activeVariantId);
                          return v ? (lang === 'zh' ? v.label_zh : v.label_en) : '';
                        })()}
                      </span>
                    ) : null}
                  </div>
                  <div className="text-xs text-[var(--muted)]">
                    {highlightRound
                      ? lang === 'zh'
                        ? `高亮：${highlightRound.team} vs ${highlightRound.opponent} R${highlightRound.round} (${highlightRound.t_start}s)`
                        : `Highlighted: ${highlightRound.team} vs ${highlightRound.opponent} R${highlightRound.round} (${highlightRound.t_start}s)`
                      : lang === 'zh'
                      ? '叠加最多 12 个实例的投掷→落点弧线（点下方回合单看）'
                      : 'Overlay of up to 12 real throw-to-land arcs (click a round to isolate)'}
                  </div>
                </div>
                <button
                  type="button"
                  onClick={() => setShowFlashes((v) => !v)}
                  className={`inline-flex h-8 shrink-0 items-center gap-1.5 rounded-md border px-2.5 text-xs font-medium ${
                    showFlashes
                      ? 'border-[var(--accent)]/40 bg-[var(--accent-soft)] text-[var(--accent)]'
                      : 'border-[var(--border-strong)] bg-[var(--surface)] text-[var(--muted)]'
                  }`}
                >
                  <Layers size={13} />
                  {lang === 'zh' ? '闪光' : 'Flashes'}
                </button>
              </div>

              <PackageOverlayCanvas
                pkg={selectedPkg}
                anchors={summary.anchors}
                highlightRound={highlightRound}
                activeVariantId={activeVariantId}
                lang={lang}
                showFlashes={showFlashes}
              />

              {/* Clickable hit rounds */}
              <div className="overflow-hidden rounded-lg border border-[var(--border)] bg-[var(--surface)]">
                <div className="flex items-center justify-between border-b border-[var(--border)] bg-[var(--surface-2)] px-3 py-2 text-xs font-semibold text-[var(--muted)]">
                  <span>
                    {lang === 'zh' ? '命中回合实例（从 t-28s 前置阶段开始回放）' : 'Sample rounds (replay from t-28s)'}
                  </span>
                  <span className="mono tabular">{visibleExamples.length}</span>
                </div>
                <div className="max-h-64 divide-y divide-[var(--border)] overflow-y-auto">
                  {visibleExamples.map((ex) => {
                    const isHl = highlightRound?.id === ex.id;
                    return (
                      <div
                        key={ex.id}
                        onMouseEnter={() => setHighlightRound(ex)}
                        className={`flex items-center justify-between gap-2 px-3 py-2 text-xs transition-colors ${
                          isHl ? 'bg-[var(--accent-soft)]' : 'hover:bg-[var(--surface-2)]'
                        }`}
                      >
                        <button
                          type="button"
                          onClick={() => setHighlightRound(isHl ? null : ex)}
                          className="min-w-0 flex-1 text-left"
                        >
                          <div className="truncate font-semibold text-[var(--text)]">
                            {ex.team} vs {ex.opponent} · R{ex.round}
                          </div>
                          <div className="truncate text-[var(--muted)] tabular">
                            {ex.event.replace(' 2026', '')} · {ex.t_start.toFixed(0)}s ·{' '}
                            {ECON_LABEL[lang][ex.econ_tier] ?? ex.econ_tier} ·{' '}
                            <span className={ex.t_won ? 'font-medium text-[var(--accent)]' : 'text-[var(--kill)]'}>
                              {ex.t_won ? (lang === 'zh' ? 'T胜' : 'T W') : lang === 'zh' ? 'T负' : 'T L'}
                            </span>
                          </div>
                        </button>
                        <button
                          type="button"
                          onClick={() =>
                            onOpenReplay({
                              matchKey: ex.match_key,
                              round: ex.round,
                              startSecond: ex.replay_start,
                              anchorSecond: ex.t_start,
                              title: `${ex.team} vs ${ex.opponent} · R${ex.round}`,
                              subtitle: `${lang === 'zh' ? selectedPkg.family_zh : selectedPkg.family_en} · ${
                                lang === 'zh' ? ex.sig_zh : ex.sig_en
                              } · t=${ex.t_start.toFixed(1)}s`,
                            })
                          }
                          className="inline-flex h-7 shrink-0 items-center gap-1 rounded border border-[var(--border-strong)] bg-[var(--surface)] px-2 text-xs font-medium text-[var(--text)] hover:border-[var(--accent)] hover:text-[var(--accent)]"
                        >
                          <Play size={11} />
                          {lang === 'zh' ? '回放' : 'Replay'}
                        </button>
                      </div>
                    );
                  })}
                </div>
              </div>
            </div>
          ) : null}
        </div>
      )}
    </div>
  );
}
