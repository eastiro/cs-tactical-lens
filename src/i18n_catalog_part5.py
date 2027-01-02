"""English translations added during the V5 UX, search, and modularization pass."""

from __future__ import annotations

PART_FIVE: dict[str, str] = {
    # ── Headings & labels ──────────────────────────────────────────────
    "### 回合样本索引": "### Round sample index",
    "### 按队伍系列浏览": "### Browse by team series",
    "### 直搜比赛": "### Search matches directly",
    "### 阵型证据表": "### Formation evidence table",
    "**公开 Showcase**": "**Public showcase**",
    "12–20 秒": "12–20 s",
    "12–20s": "12–20s",
    "8 Hz 轻量轨迹演示，不进入跨队研究结论。":
        "8 Hz lightweight trajectory demo; excluded from cross-team conclusions.",
    "单场 / 单队辅助分析": "Single match / single team aids",
    "未选择": "None selected",
    "无本地包": "No local bundle",
    "不限": "Any",
    "← 返回工作台": "← Back to workspace",
    "≤ {} 秒": "≤ {} s",
    "上一回合": "Previous round",
    "下一回合": "Next round",
    "去回放": "Open replay",
    "加载 Showcase": "Load showcase",
    "互换队伍 A 与队伍 B": "Swap Team A and Team B",

    # ── Top rail & panels ──────────────────────────────────────────────
    '<div class="product-rail"><span><span class="rail-index">CTL</span> · CS2 战术复盘工作台</span><span class="rail-status">本地语料已载入</span></div>':
        '<div class="product-rail"><span><span class="rail-index">CTL</span> · CS2 tactical review workbench</span><span class="rail-status">Local corpus loaded</span></div>',
    '<div class="boundary-bar">已校验比分：{} {} : {} · {}。本页仅覆盖单场客观事实，既定战术需结合“多场样本”中的同队同图多场比赛；本页不提供 AI 猜测意图或自动评价。中期站位变化不是队伍意图。</div>':
        '<div class="boundary-bar">Verified score: {} {} : {} · {}. Single-match facts only; established tactics require multi-match same-team same-map data in Samples. No AI intent inference or auto-grading is provided; mid-round shifts do not represent team intent.</div>',
    '<div class="boundary-bar">每条结论均标明比赛数、有效回合数与可复核回合索引。重复出现的结构不等于默认战术；不对中期站位做主观意图推断。当前比较筛选开放手枪局 / 全起 / 半起 / 刚枪 / 经济局（及全部汇总）；混合与不确定标签保留在数据中，但不进入当前比较筛选。</div>':
        '<div class="boundary-bar">Every claim lists match count, valid rounds, and auditable round references. Repeated structures do not equal default tactics, and mid-round shifts do not imply intent. The comparison filter opens pistol, full buy, half buy, force buy, and eco (plus all-round totals); mixed and uncertain labels stay in the data outside the comparison filter.</div>',
    '<div class="series-summary"><span class="stat"><span class="stat-value">{} 场比赛</span></span><span class="stat-divider">|</span><span class="stat"><span class="stat-value">{} 个回合样本</span></span><span class="stat-divider">|</span><span class="stat"><span class="stat-value">{} 个接触前有效样本</span></span><span class="stat-divider">|</span><span class="stat"><span class="stat-value">{} 秒取样点</span></span><span class="stat-divider">|</span><span class="stat"><span class="stat-value">已分类</span><span class="stat-label"> 经济范围</span></span></div>':
        '<div class="series-summary"><span class="stat"><span class="stat-value">{} matches</span></span><span class="stat-divider">|</span><span class="stat"><span class="stat-value">{} rounds</span></span><span class="stat-divider">|</span><span class="stat"><span class="stat-value">{} valid pre-contact</span></span><span class="stat-divider">|</span><span class="stat"><span class="stat-value">{} s checkpoint</span></span><span class="stat-divider">|</span><span class="stat"><span class="stat-value">Classified</span><span class="stat-label"> economy</span></span></div>',
    '<div class="tactical-finding"><div class="finding-kicker">R{} / {}</div><div class="finding-title">{}</div><div class="finding-summary">{}</div></div>':
        '<div class="tactical-finding"><div class="finding-kicker">R{} / {}</div><div class="finding-title">{}</div><div class="finding-summary">{}</div></div>',
    '<div class="tactical-table-wrap"><table class="tactical-table"><thead><tr><th>{}人数结构</th><th>{} 样本 · 占比</th><th>占比对比</th><th>{} 样本 · 占比</th><th>覆盖场数 {} / {}</th><th>占比差（{}−{}）</th></tr></thead><tbody>{}</tbody></table></div>':
        '<div class="tactical-table-wrap"><table class="tactical-table"><thead><tr><th>{} structure</th><th>{} n · share</th><th>Share split</th><th>{} n · share</th><th>Matches {} / {}</th><th>Gap ({}−{})</th></tr></thead><tbody>{}</tbody></table></div>',
    '<div class="tactical-table-wrap"><table class="tactical-table"><thead><tr><th>选手</th><th>装备</th><th>装备价值</th><th>护甲</th><th>头盔</th><th>拆包器</th><th>余额</th></tr></thead><tbody>{}</tbody></table></div>':
        '<div class="tactical-table-wrap"><table class="tactical-table"><thead><tr><th>Player</th><th>Loadout</th><th>Value</th><th>Armor</th><th>Helmet</th><th>Kit</th><th>Cash</th></tr></thead><tbody>{}</tbody></table></div>',
    '<div class="workspace-command"><div class="workspace-command-copy"><div class="workspace-command-title">先发现差异，再回到具体回合验证。</div><div class="workspace-command-summary">将同一地图、相同阵营与经济状态下的接触前结构放到同一口径中比较。每项结论都保留样本分母、覆盖场数和可回放证据入口，不推测主观战术意图。</div></div><div class="workspace-command-stats"><div class="workspace-command-stat"><span class="stat-name">已验证系列</span><span class="stat-number">{}</span></div><div class="workspace-command-stat"><span class="stat-name">样本内队伍</span><span class="stat-number">{}</span></div><div class="workspace-command-stat is-live"><span class="stat-name">可比较地图</span><span class="stat-number">{}</span></div></div></div>':
        '<div class="workspace-command"><div class="workspace-command-copy"><div class="workspace-command-title">Spot the gap, then verify the round.</div><div class="workspace-command-summary">Compare pre-contact structures on the same map, side, and economy lens. Every readout retains its denominator, match coverage, and replayable round reference — no tactical intent inferred.</div></div><div class="workspace-command-stats"><div class="workspace-command-stat"><span class="stat-name">Verified series</span><span class="stat-number">{}</span></div><div class="workspace-command-stat"><span class="stat-name">Teams</span><span class="stat-number">{}</span></div><div class="workspace-command-stat is-live"><span class="stat-name">Comparable maps</span><span class="stat-number">{}</span></div></div></div>',
    '<div class="workspace-duel"><div class="workspace-duel-team"><div class="workspace-duel-side">队伍 A / 本地系列</div><div class="workspace-duel-name">{}</div><div class="workspace-duel-meta">系列总计 · <strong>{} 场</strong> · {} 个有效样本 · {}</div></div><div class="workspace-duel-center"><div class="workspace-duel-map">{}</div><div class="workspace-duel-context side-{}">{} 方 · {} · {}</div></div><div class="workspace-duel-team right"><div class="workspace-duel-side">队伍 B / 本地系列</div><div class="workspace-duel-name">{}</div><div class="workspace-duel-meta">系列总计 · <strong>{} 场</strong> · {} 个有效样本 · {}</div></div></div>':
        '<div class="workspace-duel"><div class="workspace-duel-team"><div class="workspace-duel-side">Team A / series</div><div class="workspace-duel-name">{}</div><div class="workspace-duel-meta">Series total · <strong>{} matches</strong> · {} valid · {}</div></div><div class="workspace-duel-center"><div class="workspace-duel-map">{}</div><div class="workspace-duel-context side-{}">{} side · {} · {}</div></div><div class="workspace-duel-team right"><div class="workspace-duel-side">Team B / series</div><div class="workspace-duel-name">{}</div><div class="workspace-duel-meta">Series total · <strong>{} matches</strong> · {} valid · {}</div></div></div>',
    '<div class="workspace-metric-grid"><div class="workspace-metric"><div class="workspace-metric-label">{} · {} 方样本</div><div class="workspace-metric-value">{} / {}</div><div class="workspace-metric-note">有效样本 / 覆盖比赛</div></div><div class="workspace-metric"><div class="workspace-metric-label">{} · {} 方样本</div><div class="workspace-metric-value">{} / {}</div><div class="workspace-metric-note">有效样本 / 覆盖比赛</div></div><div class="workspace-metric"><div class="workspace-metric-label">{} 首次交火</div><div class="workspace-metric-value">{}</div><div class="workspace-metric-note">有效样本中位时间</div></div><div class="workspace-metric"><div class="workspace-metric-label">{} 首次交火</div><div class="workspace-metric-value">{}</div><div class="workspace-metric-note">有效样本中位时间</div></div></div>':
        '<div class="workspace-metric-grid"><div class="workspace-metric"><div class="workspace-metric-label">{} · {} samples</div><div class="workspace-metric-value">{} / {}</div><div class="workspace-metric-note">Valid / matches</div></div><div class="workspace-metric"><div class="workspace-metric-label">{} · {} samples</div><div class="workspace-metric-value">{} / {}</div><div class="workspace-metric-note">Valid / matches</div></div><div class="workspace-metric"><div class="workspace-metric-label">{} first contact</div><div class="workspace-metric-value">{}</div><div class="workspace-metric-note">Median in valid rounds</div></div><div class="workspace-metric"><div class="workspace-metric-label">{} first contact</div><div class="workspace-metric-value">{}</div><div class="workspace-metric-note">Median in valid rounds</div></div></div>',
    '<div class="workspace-signal"><div class="workspace-signal-main"><div class="workspace-signal-kicker">最大描述性差异 · {}</div><div class="workspace-signal-title">{} <span class="workspace-signal-value">{}</span></div><div class="workspace-signal-copy">当前样本中，{} 在这一结构上的占比更高。{} 为 {}，{} 为 {}。</div></div><div class="workspace-signal-note"><strong>该结构的证据覆盖</strong>{}：{} 个样本 / {} 场<br>{}：{} 个样本 / {} 场<br>{}</div></div>':
        '<div class="workspace-signal"><div class="workspace-signal-main"><div class="workspace-signal-kicker">Largest descriptive gap · {}</div><div class="workspace-signal-title">{} <span class="workspace-signal-value">{}</span></div><div class="workspace-signal-copy">In the current sample, {} uses this structure more often ({}: {}, {}: {}).</div></div><div class="workspace-signal-note"><strong>Match coverage for this structure</strong>{}: {} samples / {} matches<br>{}: {} samples / {} matches<br>{}</div></div>',

    # ── Filters, search & controls ─────────────────────────────────────
    "仅本地可回放": "Local replay only",
    "例如 Falcons、Mirage、Dust2": "e.g. Falcons, Mirage, Dust2",
    "全部道具事件": "All utility events",
    "共 {} 场去重比赛": "{} unique matches",
    "关键词检索": "Keyword filter",
    "分布表排序": "Sort distribution",
    "匹配 {} 条证据回合 · 可回放 {} 条 · {}口径":
        "{} matching rounds · {} replayable · {} lens",
    "只看可回放（本地已有 Demo）": "Replayable only (local demo present)",
    "地图筛选": "Map filter",
    "对手筛选": "Opponent filter",
    "按地图筛选": "Filter by map",
    "按队伍筛选": "Filter by team",
    "搜索队伍 / 赛事 / 日期": "Search team / event / date",
    "覆盖档位": "Coverage tier",
    "选择队伍系列": "Select team series",
    "队伍筛选": "Team filter",
    "赛事 / 对手 / 日期": "Event / opponent / date",
    "赛事 / 对手 / 日期 / 回合": "Event / opponent / date / round",
    "页码（共 {} 页）": "Page (of {})",
    "首次交火时间上限": "First contact limit",
    "空格播停 · ←/→ 微调": "Space play/pause · ←/→ ±1s",
    "常规烟、闪、雷默认隐藏；打开后可在事件列表中查看完整投掷记录。":
        "Routine smokes, flashes, and HEs stay hidden by default; enable to show all throws.",

    # ── Dynamic status, captions & empty states ────────────────────────
    "R{} 首次交火后约 5 秒：{}。这是状态快照，不是战术意图判断。":
        "About 5 s after first contact in R{}: {}. Status snapshot only, not tactical intent.",
    "R{} 首次交火（{}s）后约 5 秒：本队 {}，对手 {}。":
        "About 5 s after R{} first contact ({}s): team {}, opponent {}.",
    "{} vs {} · {} · 8 Hz 轻量轨迹，无需完整本地语料即可体验":
        "{} vs {} · {} · 8 Hz light trajectory, runs without the full local corpus",
    "{} 数据的 `economy_label` 列不存在，经济状态筛选已跳过。":
        "{} lacks an `economy_label` column; economy filter skipped.",
    "{} 方 · 0:20": "{} side · 0:20",
    "{} 方 · {}{}：没有匹配的具体回合证据。尝试放宽结构、对手或关键词筛选。":
        "{} side · {}{}: no matching rounds. Relax structure, opponent, or keyword filters.",
    "{} 方当前经济口径暂无可比较的有效结构样本。":
        "No comparable valid samples on {} side under this economy lens.",
    "{} 条样本 · 覆盖 {} 场比赛": "{} samples · {} matches",
    "{} 获胜": "{} wins",
    "仅统计 Demo 直接记录的 HE/燃烧弹敌方伤害和闪光助攻，不推算烟雾视野收益。":
        "Counts only HE/fire damage and flash assists recorded by the demo; smoke value is not estimated.",
    "冻结结束时的可观测装备与账户余额快照。用于复核经济标签，不单独推断购买意图。":
        "Observable loadout and cash snapshot at freeze end; verifies economy labels without inferring intent.",
    "占比条左橙为 {}、右蓝为 {}；占比差 = {} − {}，正值仅表示前者在当前样本中占比更高。":
        "Bars: {} (left, amber) vs {} (right, blue). Gap = {} − {}; positive means the first team appears more often here.",
    "只看首次交火前的 0:20 快照。人数结构按存活选手在 A、B、中路和本方出生点附近计数；只有相同结构至少出现两次才标记为本场重复结构。":
        "Uses only the 0:20 pre-contact snapshot (alive players in A, B, mid, and spawn). A structure counts as repeated only when seen at least twice.",
    "只观察首次实际交火前（首次交火指首个敌我伤害事件，无伤害时回退到首杀）、指定秒数仍在场的站位结构；可按经济状态、比赛、结构与关键词检索并直跳回放。":
        "Pre-contact setups only (first contact = first opposing damage, falling back to first kill); filter by economy, match, structure, or keyword and jump straight into replay.",
    "“至少覆盖 3 场比赛”表示同一接触前人数结构出现在至少 3 场不同比赛中，不是一场比赛重复三次，也不代表默认战术。":
        "'3+ matches' means the same pre-contact structure appears in at least 3 distinct matches — not one match repeated three times, and not a default tactic.",
    "可按关键词直搜比赛，或从研究工作台证据行进入。":
        "Search matches directly by keyword, or open one from an evidence row in Research.",
    "将跳到 R{} 的 {}。": "Jumps to R{} at {}.",
    "当前为全部经济状态汇总（各回合沿用其对应经济类型的 12–20 秒接触前取样点）；可切换单个经济状态严格同口径比较。":
        "Showing all economy states combined (each round keeps its 12–20 s pre-contact checkpoint). Pick one economy state for a strict like-for-like comparison.",
    "当前分析对局：{} vs {} · {}（{} 回合）":
        "Active match: {} vs {} · {} ({} rounds)",
    "当前档位没有可配对地图，已显示全部档位。":
        "No pairable maps in this tier; showing all tiers.",
    "当前比赛：{} vs {} · {}": "Active match: {} vs {} · {}",
    "当前比较范围没有两份可用的同图 series。先在上方选择两支有本地完整样本的队伍。":
        "No two verified same-map series are available for this scope. Pick two teams above.",
    "当前没有可用的本地 team-map series。": "No verified local team-map series available.",
    "当前筛选条件没有样本。尝试放宽比赛、结构、经济或关键词筛选。":
        "No samples match these filters. Relax match, structure, economy, or keyword filters.",
    "把 {} 作为 {} 方的 {} 个回合都停在 {}；其中 {} 个回合仍在进行，共 {} 条存活位置观测。":
        "{} ({} side) stopped at {} across {} rounds; {} were still live ({} alive observations).",
    "时间从冻结结束开始（时基 {} tick/s）。橙色 = T，蓝色 = CT，红叉 = 击杀点，空心圆 = 道具落点；轨迹覆盖前 8 秒。":
        "Elapsed from freeze end ({} tick/s). Amber = T, blue = CT, red X = kill, open circle = utility landing; trails cover the prior 8 s.",
    "本场没有足够的 T 方先拿首杀样本可汇总；请直接使用回放核对具体过程。":
        "Not enough T-side opening-kill rounds to summarize; review rounds in Replay.",
    "本场首次交火证据不足，无法生成摘要。":
        "Insufficient first-contact evidence for a match summary.",
    "此页面用于复核已选中的比较证据回合。":
        "Review the selected cross-team evidence round here.",
    "比赛时钟从 1:55 倒计时，下包后切换为 40 秒炸弹时钟（时基 {} tick/s）。橙色 = T，蓝色 = CT。":
        "Match clock counts down from 1:55 and switches to 40 s after plant ({} tick/s). Amber = T, blue = CT.",
    "没有匹配的比赛记录；尝试清空关键词或取消“仅本地可回放”。":
        "No matching matches found; clear the keyword or disable 'Local replay only'.",
    "直接按队伍、结构、对手或关键词检索证据回合，点击行尾按钮即可载入本地回放。":
        "Filter evidence rounds by team, structure, opponent, or keyword, then click Replay on any row.",
    "研究证据回放：{} vs {} · {}{}":
        "Evidence replay: {} vs {} · {}{}",
    "聚合点用于快速定位本场位置证据，不代表单秒习惯或视野控制。":
        "Aggregated dots help locate positional evidence; they do not represent habits or vision control.",
    "该筛选组合没有可用 series，已显示全部。":
        "No series match this filter combination; showing all.",
    "请先从下方检索比赛，或从研究工作台的证据行直接进入回放。":
        "Search for a match below, or jump directly from an evidence row in Research.",
    "阶梯线表示双方存活人数；菱形与炸弹标记均来自本回合 Demo 事件，点击节点可跳转回放时刻。":
        "Step lines track alive counts; diamonds and bomb markers come from demo events. Click any marker to seek.",
}
