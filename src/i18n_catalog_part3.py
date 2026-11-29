"""Third catalog part: whole HTML panel templates and remaining sentences.

These are the multi-line f-string templates the codemod wraps as one unit, plus
the sentences whose exact source text only became visible once placeholders were
resolved. Keys are the exact Chinese source, including leading newlines.
"""

from __future__ import annotations

PART_THREE: dict[str, str] = {
    # ── Table column headers (see render_dark_table) ───────────────────
    '区域': 'Area',
    '位置观测数': 'Position observations',
    '覆盖回合': 'Rounds covered',
    '回合': 'Round',
    '首杀时间': 'First kill time',
    '首杀方': 'First kill for',
    '位置': 'Position',
    '结果': 'Result',
    '击杀者': 'Killer',
    '被击杀者': 'Victim',
    '项目': 'Item',
    '数量': 'Count',
    '有效接触前样本': 'Valid pre-contact samples',
    '赛事': 'Event',
    '对手': 'Opponent',
    '日期': 'Date',
    '首次交火': 'First contact',
    '样本状态': 'Sample status',
    '接触前人数结构': 'Pre-contact player-count structure',
    '战队': 'Team',
    '阵营': 'Side',
    '置信度': 'Confidence',
    '人数结构': 'Player-count structure',
    '有效回合数': 'Valid rounds',
    '覆盖比赛数': 'Matches covered',
    '在本阵营有效样本中的占比': 'Share of valid samples on this side',
    '队伍': 'Team',
    '首杀': 'First kills',
    '首杀回合占比': 'Share of rounds with a first kill',
    '首接触中位秒数': 'Median first-contact seconds',
    '道具': 'Utility',
    '有直接事件的投掷': 'Throws with direct events',
    '敌方伤害': 'Enemy damage',
    '闪光助攻': 'Flash assists',
    '选手': 'Player',
    '装备': 'Loadout',
    '装备价值': 'Loadout value',
    '护甲': 'Armor',
    '头盔': 'Helmet',
    '拆包器': 'Defuse kit',
    '余额': 'Cash',
    '胜者': 'Winner',
    '待评估': 'Not yet assessed',

    # ── Strings produced at runtime by src/ (found via t() on a variable) ──
    # economy.py: classification reasons
    '没有冻结结束快照': 'No freeze-end snapshot',
    '半场首回合按手枪局单独处理': 'First round of a half is handled as a pistol round',
    '冻结结束可识别选手不足 4 人': 'Fewer than 4 identifiable players at freeze end',
    '至少 4 人有步枪/AWP 且至少 4 人有护甲': 'At least 4 rifles/AWPs and at least 4 armored players',
    '未达全起且冻结结束剩余现金较低，队伍仍投入了非默认武器':
        'Below full buy with little cash left at freeze end, yet non-default weapons were bought',
    '少数选手有主武器，其余选手仍为低配':
        'A few players hold primary weapons; the rest are still low-tier',
    '队伍大多数只有默认手枪，未见中高档主武器':
        'Most of the team holds default pistols only; no mid- or high-tier primary',
    '介于全起与 Eco 之间的中间装备结构':
        'An intermediate loadout between full buy and eco',
    '缺少可用装备价值': 'No usable loadout value',
    '装备结构不足以区分半起、刚枪或混合购买':
        'The loadout structure cannot separate half buy, force buy or mixed purchase',
    # tactics.py: finding copy
    'T 方先拿首杀后的回合结果': 'Round outcome after the T side takes the first kill',
    '本队取得首杀': 'team took the first kill',
    '{} 本场 T 方拿到 {} 次首杀，随后赢下 {} 回合，条件转化率为 {}。这是本场结果统计，不解释首杀后的战术选择。':
        '{} took {} first kills on the T side this match and won {} of those rounds, a conditional '
        'conversion of {}. Match-level outcome statistics; does not explain post-first-kill choices.',

    # ── Whole-panel templates ─────────────────────────────────────────
    '把 {} 作为 {} 方的 {} 个回合都停在 {}；其中 {} 个回合仍在进行，共得到 {} 条存活位置观测。这里统计的是站位分布，不代表视野、地图控制或队伍偏好；它是双方十名选手互动后的结果。':
        'All {} rounds with {} on {} frozen at {}; {} were still running, giving {} alive-position '
        'observations. This counts position distribution, not vision, map control or team preference; '
        'it is the result of ten players interacting.',
    '当前回放来自研究工作台证据：{} vs {} · {}{}。默认单场 Demo 与比较证据 bundle 是两个独立来源；当前页面只用于复核这条已选证据。':
        'Replaying research-workspace evidence: {} vs {} · {}{}. The default match demo and the comparison '
        'evidence bundle are separate sources; this page only replays this one pick.',
    '当前比较范围没有两份可用的同图 series。先在上方选择两支有本地完整样本的队伍，或导入新的已校验 team-map series。':
        'The current scope has no two usable same-map series. Choose two teams with complete local samples '
        'above, or import a new validated team-map series.',
    '⚠ {} 数据的 `economy_label` 列不存在，经济状态筛选已跳过。如需经济分类，请运行 Codex 经济快照流程。':
        '⚠ {} data has no `economy_label` column, so economy filtering was skipped. Run the Codex '
        'economy-snapshot pipeline if you need economy classes.',
    '{} 本场 {} 方在 {} 的跨回合站位：地图按 A 区、B 区、中路与其他区域聚合；圆越大表示该区域的位置观测占比越高。':
        '{} cross-round positions as {} at {}: the map is aggregated into A, B, mid and other; a larger circle '
        'means a higher share of position observations in that area.',
    '{} 个完整回合的三阶段路线全部不同。本场没有可重复验证的序列，因此不会把它冒充成“典型战术”。':
        'All {} complete rounds differ across the three stages. This match has no repeatable sequence, so '
        'nothing is presented as a "typical tactic".',
    '{} 方接触前可用样本 {} 个，覆盖 {} 场比赛；图中只显示出现次数最多的 8 种人数结构。':
        '{} side has {} valid pre-contact samples across {} matches; the chart shows only the 8 most '
        'frequent player-count structures.',
    '{} 个有效回合的 0:20 人数结构各不相同；不从单个回合制造默认站位。':
        'Each of the {} valid rounds had a different 0:20 player-count structure; default positions are '
        'not invented from a single round.',
    'R{} 首次交火后约 5 秒：{}。这是状态快照，不是战术意图判断。':
        'R{} about 5 s after first contact: {}. A state snapshot, not an intent call.',
    '{} 个有效回合中，这一人数结构出现 {} 次（{}）。':
        'Of {} valid rounds, this player-count structure appeared {} times ({}).',
    '{} vs {} · {} · 8 Hz 轨迹轻量演示': '{} vs {} · {} · 8 Hz light-trajectory demo',
    '本队 {} 人 · {}；对手 {} 人 · {}': 'this team {} alive · {}; opponent {} alive · {}',
    '{} 个有效回合中，{} 个以{}为多人重心。':
        ' of {} valid rounds, {} had {} as the group\'s centre of mass.',
    '{}：{} 回合 · {} 场': '{}: {} rounds · {} matches',
    '{} 人 · {}': '{} alive · {}',
    '<div class="filter-summary">{} 条样本 · 覆盖 {} 场比赛</div>':
        '<div class="filter-summary">{} samples · {} matches covered</div>',

    # ── Chart / table hover payloads ──────────────────────────────────
    '<b>%{customdata[0]}</b><br>战术分组：%{customdata[1]}<br>主要细分位置：%{customdata[2]}<br>位置观测：%{customdata[3]}<br>覆盖回合：%{customdata[4]}<br>占比：%{customdata[5]:.0%}<extra></extra>':
        '<b>%{customdata[0]}</b><br>Tactical group: %{customdata[1]}<br>Main sub-area: %{customdata[2]}'
        '<br>Position observations: %{customdata[3]}<br>Rounds covered: %{customdata[4]}'
        '<br>Share: %{customdata[5]:.0%}<extra></extra>',
    '<b>R{} · {}</b><br>A 区 {} · B 区 {} · 中路 {} · {} {}<br>存活位置观测 {}':
        '<b>R{} · {}</b><br>A site {} · B site {} · mid {} · {} {}<br>alive-position observations {}',
    '<div class="v3-evidence-preview"><span class="v3-ev-label">选中记录</span><br>{} · {} · vs {} · {} · R{} · {} · 首次交火 {} · {}</div>':
        '<div class="v3-evidence-preview"><span class="v3-ev-label">Selected row</span><br>{} · {} · vs {} · '
        '{} · R{} · {} · first contact {} · {}</div>',

    # ── Table header templates ────────────────────────────────────────
    '<div class="tactical-table-wrap" style="margin-bottom:0.8rem;"><table class="tactical-table"><thead><tr><th>选手</th><th>装备</th><th>装备价值</th><th>护甲</th><th>头盔</th><th>拆包器</th><th>余额</th></tr></thead><tbody>{}</tbody></table></div>':
        '<div class="tactical-table-wrap" style="margin-bottom:0.8rem;"><table class="tactical-table">'
        '<thead><tr><th>Player</th><th>Loadout</th><th>Loadout value</th><th>Armor</th><th>Helmet</th>'
        '<th>Defuse kit</th><th>Cash</th></tr></thead><tbody>{}</tbody></table></div>',
    '<div class="tactical-table-wrap"><table class="tactical-table"><thead><tr><th>{}人数结构</th><th>{} 样本 · 占比</th><th>{} 样本 · 占比</th><th>覆盖场数 {} / {}</th><th>占比差（{}−{}）</th></tr></thead><tbody>{}</tbody></table></div>':
        '<div class="tactical-table-wrap"><table class="tactical-table"><thead><tr><th>{} player-count '
        'structure</th><th>{} samples · share</th><th>{} samples · share</th><th>Matches covered {} / {}</th>'
        '<th>Share gap ({}−{})</th></tr></thead><tbody>{}</tbody></table></div>',

    # ── Finding cards ─────────────────────────────────────────────────
    '<div class="tactical-finding"><div class="finding-kicker">重复路线 · 单场</div><div class="finding-title">{}</div><div class="finding-summary">{} 个完整回合重复出现，占完整样本 {}。</div><div class="finding-sample">回合证据：{}</div></div>':
        '<div class="tactical-finding"><div class="finding-kicker">Repeated route · single match</div>'
        '<div class="finding-title">{}</div><div class="finding-summary">{} complete rounds repeat this '
        'route, {} of the complete sample.</div><div class="finding-sample">Round evidence: {}</div></div>',
    '<div class="tactical-finding"><div class="finding-kicker">条件结果 · 单场</div><div class="finding-title">{}</div><div class="finding-summary">{}</div><div class="finding-sample">样本数 {} · 点击下方证据回到雷达</div></div>':
        '<div class="tactical-finding"><div class="finding-kicker">Conditional result · single match</div>'
        '<div class="finding-title">{}</div><div class="finding-summary">{}</div>'
        '<div class="finding-sample">Sample size {} · click evidence below to return to the radar</div></div>',
    '<div class="tactical-finding"><div class="finding-kicker">R{} / {}</div><div class="finding-title">{}</div><div class="finding-summary">{}</div><div class="finding-sample">Demo 直接记录 · 不推断空间收益或因果</div></div>':
        '<div class="tactical-finding"><div class="finding-kicker">R{} / {}</div><div class="finding-title">{}</div>'
        '<div class="finding-summary">{}</div><div class="finding-sample">Recorded directly by the demo · '
        'no spatial or causal inference</div></div>',

    # ── Page-role notes in the debrief sidebar ───────────────────────
    '<div style="margin:0.6rem 0 0.2rem;border-top:1px solid var(--border);padding-top:0.45rem;font-weight:600;font-size:0.84rem;line-height:1.5;color:#aeb9c8;">页面分工</div>':
        '<div style="margin:0.6rem 0 0.2rem;border-top:1px solid var(--border);padding-top:0.45rem;'
        'font-weight:600;font-size:0.84rem;line-height:1.5;color:#aeb9c8;">Page roles</div>',
    '<div style="font-size:0.84rem;line-height:1.55;color:#aeb9c8;padding:0.18rem 0;"><b>本页</b>：单场 Demo 的客观摘要、首次交火与条件结果</div>':
        '<div style="font-size:0.84rem;line-height:1.55;color:#aeb9c8;padding:0.18rem 0;"><b>This page</b>: '
        'objective summary, first contact and conditional results for one demo</div>',
    '<div style="font-size:0.84rem;line-height:1.55;color:#aeb9c8;padding:0.18rem 0;"><b>多场样本</b>：同队同图、记录的接触前取样点上的重复结构索引</div>':
        '<div style="font-size:0.84rem;line-height:1.55;color:#aeb9c8;padding:0.18rem 0;"><b>Series samples</b>: '
        'repeated-structure index on recorded pre-contact sample points for one team on one map</div>',
    '<div style="font-size:0.84rem;line-height:1.55;color:#aeb9c8;padding:0.18rem 0;"><b>中期站位变化</b>：十名选手共同作用的快照，不是队伍意图</div>':
        '<div style="font-size:0.84rem;line-height:1.55;color:#aeb9c8;padding:0.18rem 0;"><b>Mid-round position '
        'changes</b>: snapshots of all ten players acting together, not team intent</div>',
}
