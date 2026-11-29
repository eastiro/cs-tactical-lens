"""Second half of the English catalog: page copy, field labels, chart text.

Split from ``i18n_catalog.py`` only to keep each file readable; both are merged
into the same lookup table.
"""

from __future__ import annotations

PART_TWO: dict[str, str] = {
    # ── Scope / boundary lines (HTML blocks) ──────────────────────────
    '<div class="scope-line"><span class="scope-mark">✓</span><span>一张真实 demo 的雷达复盘</span></div>':
        '<div class="scope-line"><span class="scope-mark">✓</span><span>Radar debrief of one real demo</span></div>',
    '<div class="scope-line"><span class="scope-mark">✓</span><span>回合、时间、选手轨迹、击杀与道具图层</span></div>':
        '<div class="scope-line"><span class="scope-mark">✓</span><span>Rounds, time, player trails, kills and utility layers</span></div>',
    '<div class="scope-line"><span class="scope-mark">✓</span><span>回合事件与条件结果均可跳回证据</span></div>':
        '<div class="scope-line"><span class="scope-mark">✓</span><span>Round events and conditional results all jump back to evidence</span></div>',
    '<div class="scope-line"><span class="scope-mark out">—</span><span>当前缺少：跨比赛默认习惯与既定战术判断</span></div>':
        '<div class="scope-line"><span class="scope-mark out">—</span><span>Missing: cross-match default habits and set-play judgement</span></div>',
    '<div class="scope-line"><span class="scope-mark out">—</span><span>本页不提供：AI 猜测意图、自动评价战术</span></div>':
        '<div class="scope-line"><span class="scope-mark out">—</span><span>Not provided: AI intent guessing, automatic tactic scoring</span></div>',
    '<div class="scope-line"><span class="scope-mark out">—</span><span>本页不提供：全地图与在线 demo 下载</span></div>':
        '<div class="scope-line"><span class="scope-mark out">—</span><span>Not provided: all-map coverage, online demo downloads</span></div>',
    '<div class="scope-line"><span class="scope-mark out">—</span><span>重复出现的结构不等于默认战术</span></div>':
        '<div class="scope-line"><span class="scope-mark out">—</span><span>A repeated structure is not a default tactic</span></div>',
    '<div class="scope-line"><span class="scope-mark out">—</span><span>中期站位变化不做队伍意图推断</span></div>':
        '<div class="scope-line"><span class="scope-mark out">—</span><span>Mid-round position changes are not read as team intent</span></div>',
    '<div class="scope-line"><span class="scope-mark">✓</span><span>每条发现带比赛数、有效回合数和具体回合索引</span></div>':
        '<div class="scope-line"><span class="scope-mark">✓</span><span>Every finding carries match count, valid rounds and a round index</span></div>',
    '<div class="scope-line"><span class="scope-mark">✓</span><span>接触前人数结构（秒数随经济状态在 12–20 秒之间）与首次交火时间的描述性比较</span></div>':
        '<div class="scope-line"><span class="scope-mark">✓</span><span>Descriptive comparison of pre-contact player-count structure (12–20 s by economy state) and first-contact timing</span></div>',
    '<div class="scope-line"><span class="scope-mark">✓</span><span>当前比较筛选开放：手枪局 / 全起 / 半起 / 刚枪 / 经济局；混合与不确定标签保留在数据中，但不进入当前比较筛选</span></div>':
        '<div class="scope-line"><span class="scope-mark">✓</span><span>Current comparison filters: pistol / full buy / half buy / force buy / eco; mixed and uncertain labels stay in the data but are not part of the current comparison</span></div>',
    '<div class="smoke-disclaimer">烟雾起点与落点按实际坐标识别；社区烟名需结合完整轨迹，不代表投掷目的</div>':
        '<div class="smoke-disclaimer">Smoke origin and landing are identified from actual coordinates; community smoke names need the full trajectory and do not state a throwing intent</div>',
    '<div class="empty-event">该时刻前无击杀或炸弹事件。</div>':
        '<div class="empty-event">No kills or bomb events before this moment.</div>',
    '<div class="empty-event">该时刻前无事件。</div>':
        '<div class="empty-event">No events before this moment.</div>',
    '<div class="round-chip {}{}" title="R{} · {} · {} 方获胜">{}</div>':
        '<div class="round-chip {}{}" title="R{} · {} · won by {}">{}</div>',

    # ── Chart hover templates (Plotly directives must survive) ─────────
    '<b>%{customdata[0]}落点</b><br>%{customdata[1]} · %{customdata[2]}<br>%{customdata[3]:.1f} 秒<extra></extra>':
        '<b>%{customdata[0]} landing</b><br>%{customdata[1]} · %{customdata[2]}<br>%{customdata[3]:.1f} s<extra></extra>',
    '<b>%{customdata[0]} → %{customdata[1]}</b><br>%{customdata[2]} · %{customdata[3]:.1f} 秒<extra></extra>':
        '<b>%{customdata[0]} → %{customdata[1]}</b><br>%{customdata[2]} · %{customdata[3]:.1f} s<extra></extra>',
    '阵型 %{y}<br>有效样本 %{x} 个<extra></extra>':
        'Formation %{y}<br>Valid samples %{x}<extra></extra>',
    '有效回合数': 'Valid rounds',
    '存活人数': 'Alive players',

    # ── Workspace narrative ───────────────────────────────────────────
    '从同图多场样本中筛选可复核的开局结构，再回到具体 Demo 证据核对。':
        'Filter auditable opening structures out of same-map series, then check them against the actual demo evidence.',
    '先发现差异，再回到具体回合验证。':
        'Find the difference first, then verify it in a specific round.',
    '将同一地图、相同阵营与经济状态下的接触前结构放到同一口径中比较。这里不猜战术意图，只把重复格局、样本覆盖和可回放证据组织成一条审计路径。':
        'Compare pre-contact structures on one map, one side and one economy state on a single scope. '
        'No intent guessing: repeated shapes, sample coverage and replayable evidence are arranged as one audit path.',
    '已验证系列': 'Verified series',
    '样本内队伍': 'Teams in sample',
    '可比较地图': 'Comparable maps',
    '构建比较': 'Build the comparison',
    '固定地图与双方阵容期，再选择阵营和经济状态。':
        'Fix the map and both roster periods, then pick a side and an economy state.',
    '已验证本地系列': 'Verified local series',
    '当前没有两份可比较的本地 team-map series。请先导入并校验至少两支队伍在同一地图上的完整样本。':
        'No two comparable local team-map series yet. Import and validate complete samples for at least two teams on the same map.',
    '经济状态筛选已跳过。如需经济分类，请运行 Codex 经济快照流程。':
        'economy filtering was skipped. Run the Codex economy-snapshot pipeline if you need economy classes.',
    '以下只比较 {} 秒时仍未发生首次交火的有效样本。频率是描述性分布，不表示默认战术；首次交火时间只作为同一批样本的另一项可核验指标。':
        'Only valid samples that had not yet made first contact at {} s are compared. Frequencies are descriptive distributions, '
        'not default tactics; first-contact timing is a second checkable metric on the same samples.',
    '最大描述性差异 · {}': 'Largest descriptive gap · {}',
    '当前样本中，{} 在这一结构上的占比更高。{} 为 {}，{} 为 {}。':
        'In the current sample {} leans on this structure more. {} is {}, {} is {}.',
    '该结构的证据覆盖': 'Evidence coverage for this structure',
    '{}：{} 个样本 / {} 场': '{}: {} samples / {} matches',
    '{}：{} 个样本 / {} 场<br>': '{}: {} samples / {} matches<br>',
    '至少一侧只覆盖 1 场比赛，优先把它视为待复核线索。':
        'At least one side covers a single match; treat this as a lead to verify.',
    '双方均有跨比赛覆盖，可以继续下钻到具体回合复核。':
        'Both sides span multiple matches; drill down to specific rounds.',
    '最强差异只用于决定先看哪一组证据；它不是统计显著性结论，也不直接等于战队的固定默认战术。':
        'The strongest gap only decides which evidence to read first. It is not a significance claim '
        'and it is not a fixed default tactic.',
    '{} 方暂无可比较的有效结构样本。': 'No comparable valid structure samples for {} side.',
    '有效样本 / 覆盖比赛': 'valid samples / matches covered',
    '有效样本内的首次交火中位': 'median first contact within valid samples',
    '没有可生成的结构分布表；请切换阵营、经济状态或比较队伍。':
        'No structure distribution to show; switch side, economy state or teams.',
    '样本数和占比保留分母与归一化频率；覆盖场数用于判断是否跨比赛重复出现。占比差 = {} 占比 − {} 占比；正值只表示前者在当前样本中占比更高。':
        'Counts and shares keep the denominator and the normalised frequency; match coverage shows whether a shape repeats across matches. '
        'Gap = {} share − {} share; a positive value only means the former leans on it more in this sample.',
    '{} 样本 · 占比': '{} samples · share',
    '覆盖场数 {} / {}': 'Matches covered {} / {}',
    '占比差（{}−{}）': 'Share gap ({}−{})',
    '这里把比较结果落到赛事、对手、日期和回合号。选中一条后可以载入对应的本地 bundle，回到真实回合复核。':
        'Comparison results land on event, opponent, date and round number. Select a row to load its local bundle '
        'and check the actual round.',
    '证据队伍': 'Evidence team',
    '证据结构': 'Evidence structure',
    '两队': 'Both teams',
    '全部结构': 'All structures',
    '全部比赛': 'All matches',
    '，结构「{}」': ', structure "{}"',
    '{} 方 · {}{}：没有匹配的具体回合证据。 尝试选择「全部结构」或「两队」，或切换到另一阵营。':
        '{} side · {}{}: no matching round evidence. Try "All structures" or "Both teams", or switch side.',
    '展开完整证据索引 · {} 条': 'Expand the full evidence index · {} rows',
    '选中记录': 'Selected row',
    '战队': 'Team',
    '赛事': 'Event',
    '对手': 'Opponent',
    '日期': 'Date',
    '日期未知': 'Date unknown',
    '阵营': 'Side',
    '置信度': 'Confidence',
    '首次交火': 'First contact',
    '跨队比较数据读取失败：{}': 'Could not read cross-team data: {}',
    '该地图暂无第二份可比较 series': 'No second comparable series on this map yet',
    '查看阵营': 'Side',
    '地图': 'Map',
    '队伍 A': 'Team A',
    '队伍 B': 'Team B',
    '队伍 A / 本地系列': 'Team A / local series',
    '队伍 B / 本地系列': 'Team B / local series',
    'Series 总计 · <strong>{} 场</strong> · {} 个有效样本 · {}':
        'Series total · <strong>{} matches</strong> · {} valid samples · {}',
    '比较只在同一张地图、相同阵营和接触前取样口径下进行。队伍与阵容期来自本地已验证的 series；新增队伍或地图后才会自动成为可选范围。':
        'Comparison stays on one map, one side and one pre-contact sampling scope. Teams and roster periods come from verified '
        'local series; new teams or maps appear once they are added.',

    # ── Match tools: tactical ─────────────────────────────────────────
    '请先选择一个已验证比赛，再使用战术模式。': 'Select a verified match before using tactical patterns.',
    '请先选择一个已验证比赛，再使用复盘报告。': 'Select a verified match before using the debrief.',
    '当前战术模式的中文区域词典与开局结构划分只完成了 Mirage。这场比赛仍可在“回放”和“复盘报告”中查看；在对应地图词典完成前，这里不会套用 Mirage 区域制造错误结论。':
        'The area dictionary and opening-structure split behind this tactical view exist for Mirage only. '
        'This match is still available in Replay and Debrief; no Mirage areas are applied here until the '
        'map has its own dictionary, because that would manufacture wrong conclusions.',
    '分析队伍': 'Team',
    '战术模式 · 复盘报告 · 多场样本': 'Tactics · Debrief · Samples',
    '这是战术模式的主证据：只看首次交火前的 0:20 快照。人数结构按存活选手在 A 区、B 区、中路和本方出生点附近的数量组成；T 方直接写“匪家”，CT 方直接写“警家”。只有相同人数结构至少出现两次，才称为本场重复结构。它比较的是区域人数，不要求由同一批选手占据相同点位；它也不解释中期反应或主观战术。':
        'This is the primary evidence in the tactical view: the 0:20 snapshot before first contact. A player-count structure is '
        'how many players are alive in A, B, mid and around the team\'s own spawn; T reads "T spawn", CT reads "CT spawn". '
        'Only a shape that appears at least twice counts as a repeated structure in this match. It compares area counts, not '
        'the same five players standing on the same spots, and it does not explain mid-round reactions or intent.',
    '个有效回合中，这一人数结构出现 ': ' valid rounds; this structure appears ',
    '次（': ' times (',
    '）。': ').',
    '没有有效样本': 'No valid samples',
    '没有仍在进行且可定位的回合。': 'No round that was still running and locatable.',
    '没有重复阵型': 'No repeated formation',
    '个有效回合的 0:20 人数结构各不相同；不从单个回合制造默认站位。':
        ' valid rounds each had a different 0:20 player-count structure; no default positions are invented from a single round.',
    '当前完整样本中没有重复证据': 'No repeated evidence in the complete sample',
    '回合证据：': 'Round evidence: ',
    '首杀转化只回答本场拿到首杀后是否最终赢下回合，不把它包装成地图控制或战术偏好。':
        'First-kill conversion only answers whether this match\'s opening kill ended in a round win. '
        'It is not packaged as map control or tactical preference.',
    '辅助视图：多回合位置观测（不代表战术习惯）':
        'Side view: multi-round position observations (not tactical habits)',
    '热区取样时刻（回合开始后）': 'Heat sample moment (after round start)',
    '黄色/蓝色点是按 A、B、中路和其他区域聚合后的空间概览；这里不研究每秒站位习惯，只帮助定位值得回放的本场位置证据。':
        'Yellow and blue dots are an aggregated spatial overview by A, B, mid and other. This is not a per-second '
        'position study; it helps locate match positions worth replaying.',
    '中文区域名采用国内赛事与 [5E 玩家版 Mirage 报点](https://csgo.5eplay.com/article/5-eplay-product-mirage-csgo-map-point-table)；游戏本身没有统一的中文报点词典。':
        'Area names follow the Chinese competitive convention and the [5E Mirage callout table](https://csgo.5eplay.com/article/5-eplay-product-mirage-csgo-map-point-table); '
        'the game itself has no single canonical callout dictionary.',
    '区域': 'Area',
    '位置观测数': 'Position observations',
    '列出 {} 作为 {} 方时每个回合的第一场击杀。位置只用于帮助回放定位；它不解释双方为什么在那里，也不等于固定战术。':
        'Lists each round\'s first kill while {} was on {}. Positions only help locate the replay; they do not explain '
        'why either side was there, and they are not a fixed tactic.',
    '当前阵营没有可定位的首次交火事件。': 'No locatable first contact for this side.',
    '未知': 'Unknown',
    '首杀时间': 'First kill time',
    '首杀方': 'First kill for',
    '位置': 'Position',
    '结果': 'Result',
    '本队获胜': 'won',
    '本队失利': 'lost',
    '击杀者': 'Killer',
    '被击杀者': 'Victim',
    '本队取得首杀': 'team took the first kill',
    '本队': 'our team',
    '对手': 'opponent',
    '跳到 R{} 的首次交火（{}s）；首次交火后约 5 秒：本队 {}，对手 {}。这是状态快照，不是意图判断。':
        'Jumps to the first contact in R{} ({} s); about 5 s after it, this team has {}, the opponent has {}. '
        'This is a state snapshot, not an intent call.',
    '样本不足': 'Insufficient sample',
    '把同一批回合分别停在 0:20、0:40、1:00，对比站位密度与多人重心。它描述可核对的位置变化，不推断队伍主观战术意图。':
        'Freeze the same rounds at 0:20, 0:40 and 1:00 to compare position density and where the group sits. '
        'It describes checkable position changes and does not infer intent.',
    '没有仍在进行且可定位的有效回合。': 'No valid round that was still running and locatable.',
    '每行是一个真实回合，每列是同一个经过时刻。单元格只显示当时的多人重心：A = A 区，B = B 区，中 = 中路，散 = 多区并列，{}；“—”表示回合已经结束。':
        'Each row is a real round, each column the same elapsed moment. Cells show only the group\'s centre at that time: '
        'A = A site, B = B site, mid = mid, split = several areas tied, {}; "—" means the round had already ended.',
    '匪 = 匪家': 'T = T spawn',
    '警 = 警家': 'CT = CT spawn',
    '重复路线 · 单场': 'Repeated route · single match',
    '个完整回合重复出现，占完整样本 {}。': ' complete rounds repeat this route, {} of the complete sample.',
    '只展示至少出现 2 次的完全相同三阶段路线；分母是 {} 个完整回合。相同重心序列不代表选手走位和战术细节完全相同。':
        'Only identical three-stage routes seen at least twice are shown; the denominator is {} complete rounds. '
        'The same centre sequence does not mean identical movement or tactical detail.',
    '没有同时覆盖三个时刻的完整回合，因此不生成重复出现序列。':
        'No complete round covers all three moments, so no repeated sequence is produced.',
    '个完整回合的三阶段路线全部不同。本场没有可重复验证的序列，因此不会把它冒充成“典型战术”。':
        ' complete rounds all differ across the three stages. This match has no repeatable sequence, so nothing is '
        'presented as a "typical tactic".',
    '这里只保留 Demo 明确记录的 HE/燃烧弹敌方伤害和闪光助攻。烟雾的视线阻断、闪光逼退枪位和协助拿空间都没有可靠事件字段，因此不评分；闪光助攻也只覆盖致盲后形成击杀助攻的极窄场景，不能代表闪光价值。击杀时间窗、下包关联和“使用道具回合胜率”均已删除。':
        'Only enemy HE/molotov damage and flash assists that the demo records explicitly are kept. Smoke line-of-sight '
        'blocking, flashes that force a player off an angle and space-taking assists have no reliable event field, so they '
        'are not scored; flash assists also cover only the narrow case where a blind leads to a kill assist. Kill windows, '
        'plant correlation and utility-round win rate were removed.',
    '当前队伍与阵营没有可分析的道具事件。': 'No analysable utility events for this team and side.',
    '道具': 'Utility',
    '有直接事件的投掷': 'Throws with direct events',
    '敌方伤害': 'Enemy damage',
    '闪光助攻': 'Flash assists',
    '查看直接事件证据': 'Direct event evidence',
    '敌方伤害 {}': 'enemy damage {}',
    '闪光助攻 {}': 'flash assists {}',
    'Demo 直接记录 · 不推断空间收益或因果': 'Recorded directly by the demo · no spatial or causal inference',

    # ── Match tools: debrief ──────────────────────────────────────────
    '复盘对象': 'Debrief subject',
    '这里不从下包点、首杀后站位或回合末路线倒推队伍偏好。既定战术与默认习惯需要同队、同图、多场比赛的接触前样本。':
        'Team preferences are not inferred backwards from plant sites, post-first-kill positions or end-of-round routes. '
        'Set plays and default habits need pre-contact samples across several matches of the same team on the same map.',
    '本场首次交火证据不足，无法生成摘要 —— 这不代表没有发生交火，而是数据尚不足以可靠定位每次接触。':
        'Not enough first-contact evidence for a summary. That does not mean no contact happened; the data cannot yet '
        'locate each contact reliably.',
    '可定位首次交火': 'Locatable first contacts',
    '本队拿到首杀': 'First kills taken',
    '首杀后赢下': 'Won after first kill',
    '这是本场的条件结果：只有在本队实际拿到首杀的回合中统计转化率；它不解释首杀之后采取了什么战术。':
        'A conditional result for this match: conversion is counted only in rounds where this team actually took the '
        'first kill. It does not explain what was played afterwards.',
    '本场没有足够的 T 方先拿首杀样本可汇总；请直接使用回合复盘核对具体过程。':
        'Not enough T-side first kills to summarise; use the round replay to check the sequence directly.',
    '条件结果 · 单场': 'Conditional result · single match',
    '样本数 {} · 点击下方证据回到雷达': 'Sample size {} · click evidence below to return to the radar',
    '本场结果统计，不解释首杀后的战术选择。': 'Match-level outcome statistics; does not explain post-first-kill choices.',
    'T 方先拿首杀后的回合结果': 'Round outcome after the T side takes the first kill',
    '本场 T 方拿到 {} 次首杀，随后赢下 {} 回合，条件转化率为 {}。':
        'The T side took {} first kills and won {} of those rounds, a conditional conversion of {}.',
    '首杀证据表': 'First-kill evidence table',
    '队伍': 'Team',
    '首杀': 'First kills',
    '首杀回合占比': 'Share of rounds with a first kill',
    '首接触中位秒数': 'Median first-contact seconds',
    '交火证据索引': 'Contact evidence index',
    '首杀区域': 'First contact area',
    '页面分工': 'Page roles',
    '本页': 'This page',
    '本页：单场 Demo 的客观摘要、首次交火与条件结果': 'This page: objective summary, first contact and conditional results for one demo',
    '多场样本': 'Series samples',
    '多场样本：同队同图、记录的接触前取样点上的重复结构索引': 'Series samples: repeated-structure index on recorded pre-contact sample points for one team on one map',
    '中期站位变化': 'Mid-round position changes',
    '中期站位变化：十名选手共同作用的快照，不是队伍意图': 'Mid-round changes: snapshots of all ten players acting together, not team intent',
    '本报告只覆盖 {}。': 'This report covers {} only.',

    # ── Match tools: series ───────────────────────────────────────────
    '这里只观察首次实际交火前、指定秒数仍在场的站位结构。首次交火指首个敌我伤害事件（没有伤害记录时回退到首杀）；人数结构指该样本记录的接触前取样点上仍存活选手的区域计数，二者不是同一时刻。它是可追溯样本，不是默认战术判定；经济分类已可用，可按整队装备特征筛选。':
        'Only position structures on the field before actual first contact, at the recorded second, are observed. First contact means the '
        'first damage event between opposing players (falling back to the first kill when no damage is recorded); the player-count '
        'structure is the area count of players still alive at that pre-contact sample point, so they are not the same instant. '
        'These are traceable samples, not a default-tactic judgement; economy classes are available for filtering by team loadout.',
    '这里的“可用样本”不是好回合或坏回合：只表示取样时仍有可定位的存活位置，且首次交火晚于该取样点。Rush 或早交火回合不是无用，只是不能用于估计接触前开局结构。':
        '"Usable sample" is not a good or bad round: it only means a locatable alive position existed at the sample moment and first '
        'contact came later. Rush or early-contact rounds are not useless; they just cannot estimate pre-contact opening structure.',
    '场比赛': ' matches',
    '个回合样本': ' round samples',
    '个接触前有效样本': ' valid pre-contact samples',
    '秒取样点': ' s sample point',
    '已分类': 'Classified',
    ' 经济范围': ' economy scope',
    '系列证据摘要': 'Series evidence summary',
    '接触前可用样本': 'Valid pre-contact samples',
    '覆盖比赛': 'Matches covered',
    '至少覆盖 3 场比赛': 'Covering at least 3 matches',
    '首次交火中位': 'Median first contact',
    '最高频结构：': 'Most frequent structure: ',
    '回合 · ': ' rounds · ',
    ' 场': ' matches',
    '这是重复格局索引，不是默认战术结论。上方数字随阵营筛选变化；具体回合可在下方索引中逐条复核。':
        'A repeated-pattern index, not a default-tactic conclusion. The numbers above follow the side filter; individual '
        'rounds can be checked in the index below.',
    '{} 方没有可用的接触前阵型样本。': 'No usable pre-contact formation samples for {} side.',
    '方接触前可用样本 {} 个，覆盖 {} 场比赛；图中只显示出现次数最多的 8 种人数结构。':
        ' side has {} valid pre-contact samples across {} matches; the chart shows only the 8 most frequent player-count structures.',
    '有效接触前样本': 'Valid pre-contact samples',
    '交火过早而排除': 'Excluded: contact before sample',
    '结束或缺位置': 'Excluded: round ended or missing position',
    '项目': 'Item',
    '数量': 'Count',
    '排除的回合不会用最后位置补齐。早于采样时刻已交火的回合，其位置已受对抗影响，不能作为接触前开局结构的证据。':
        'Excluded rounds are not padded with a last known position. A round that had already made contact before the sample '
        'moment has contested positions and cannot evidence pre-contact structure.',
    '人数结构': 'Player-count structure',
    '比赛范围': 'Match scope',
    '只看接触前可用样本': 'Valid pre-contact samples only',
    '只看“至少覆盖 3 场比赛”的结构': 'Only structures covering at least 3 matches',
    '“至少覆盖 3 场比赛”表示同一接触前人数结构在至少 3 场不同比赛出现，不是一场比赛重复三次，也不代表默认战术。':
        '"Covering at least 3 matches" means the same pre-contact player-count structure appears in at least 3 different '
        'matches — not three rounds in one match, and not a default tactic.',
    '条样本 · 覆盖 {} 场比赛': ' samples · {} matches covered',
    '当前筛选条件没有样本。尝试放宽比赛或结构筛选，或切换阵营。':
        'No samples under the current filters. Relax the match or structure filter, or switch side.',
    '样本状态': 'Sample status',
    '接触前人数结构': 'Pre-contact player-count structure',
    '有效': 'valid',
    '排除': 'excluded',
    '当前显示 {} 条样本（最多 30 条）。这里是跨比赛索引：可看到赛事、回合号、首次交火时间和接触前人数结构；完整过程请在“回放”中选择对应本地比赛后复核。':
        'Showing {} samples (at most 30). This is a cross-match index: event, round number, first-contact time and '
        'pre-contact structure. Check the full sequence in Replay against the matching local match.',
    '没有阵型证据表可显示。': 'No formation evidence table to show.',
    '有效样本': 'Valid samples',
    '有效回合数': 'Valid rounds',
    '覆盖比赛数': 'Matches covered',
    '在本阵营有效样本中的占比': 'Share of valid samples on this side',
    '同一人数结构跨多场出现，只说明它是值得回看的重复格局。没有经济局分类、暂停信息和队内语音时，不能从姿势分布推断既定战术。':
        'A structure appearing across several matches only means it is a repeated pattern worth reviewing. Without economy '
        'classes, pause information and team comms, a position distribution cannot be turned into a set play.',
    '多场样本尚未准备好：{}': 'Series samples are not ready: {}',
    '全场': 'Full',

    # ── Remaining short labels and event-feed fragments ───────────────
    '<b>R{} · {}</b><br>此前回合已经结束': '<b>R{} · {}</b><br>the round had already ended here',
    '<b>R{}</b><br>{} {}本回合': '<b>R{}</b><br>{} {} the round',
    '<b>{}</b> 击杀 {} · {}': '<b>{}</b> killed {} · {}',
    '<b>{}</b> 投出 {}': '<b>{}</b> threw {}',
    '<b>{}</b> 投出{}': '<b>{}</b> threw {}',
    'M9 刺刀': 'M9 Bayonet',
    '{} · {} 场 · {}': '{} · {} matches · {}',
    '{} 回合': '{} rounds',
    '{} 秒': '{} s',
    '{}人数结构': '{} player-count structure',
    '下包': 'planted the bomb',
    '丢下 C4': 'dropped the C4',
    '捡起 C4': 'picked up the C4',
    '炸弹爆炸': 'bomb detonated',
    '拆包': 'defused the bomb',
    '中': 'Mid',
    '散': 'Split',
    '胜': 'Win',
    '负': 'Loss',
    '匪家': 'T spawn',
    '警家': 'CT spawn',
    '双持贝瑞塔': 'Dual Berettas',
    '沙漠之鹰': 'Desert Eagle',
    '覆盖回合': 'Rounds covered',
    '回放': 'Replay',
    '页面': 'Page',
    '工具': 'Tool',
    '同图接触前结构 · 可回到具体回合复核':
        'Pre-contact structure on one map · every claim goes back to a round',
    '当前范围：{} · {} vs {}': 'Current scope: {} · {} vs {}',
    '这个时刻没有仍在进行且可定位的回合。可以把时间向前调整。':
        'No round was still running and locatable at this moment. Move the time earlier.',
    '这些是单场/单队辅助工具，不构成跨队比较结论。':
        'These are single-match / single-team aids; they are not cross-team conclusions.',
    '队伍、地图与阵容期只从本地已验证的 series 中出现；具体回合证据可载入本地回放。':
        'Teams, maps and roster periods come only from verified local series; round evidence can be '
        'loaded into the local replay.',
}
