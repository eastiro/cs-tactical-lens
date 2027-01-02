"""English catalog. Edit translations here; keys are the Chinese source text.

Conventions
-----------
* Keys must match the Chinese source exactly — that is how ``t()`` finds them.
* ``{}`` placeholders are positional and may be reordered freely.
* Keep HTML tags, class names and Plotly directives (``%{...}``, ``<extra>``)
  intact: they are layout, not copy.
* Tone: analyst shorthand. Say what happened and what the baseline is. Never
  tell the reader what to conclude, and never invent intent.

The catalog is assembled from three modules purely for readability; the lookup
table is a single dict.
"""

from __future__ import annotations

from .i18n_catalog_part2 import PART_TWO
from .i18n_catalog_part3 import PART_THREE
from .i18n_catalog_part4 import PART_FOUR
from .i18n_catalog_part5 import PART_FIVE
from .i18n_labels import LABEL_CATALOG, PLAYER_CATALOG

ENGLISH_CATALOG: dict[str, str] = {
    # ── Page titles, section labels, kickers ──────────────────────────
    "### 研究工作台": "### Research workspace",
    "### 研究证据回放": "### Evidence replay",
    "### 手动回放": "### Manual replay",
    "### 公开 Showcase": "### Public showcase",
    "### 回放": "### Replay",
    "### 单场工具": "### Match tools",
    '<div class="kicker"><span class="dot"></span>研究工作台 · 已验证系列</div>':
        '<div class="kicker"><span class="dot"></span>Research workspace · verified series</div>',
    '<div class="kicker"><span class="dot"></span>证据回放 · 跨队样本</div>':
        '<div class="kicker"><span class="dot"></span>Evidence replay · cross-team sample</div>',
    '<div class="kicker"><span class="dot"></span>手动回放 · 当前对局</div>':
        '<div class="kicker"><span class="dot"></span>Manual replay · current match</div>',
    '<div class="kicker"><span class="dot"></span>REPLAY</div>':
        '<div class="kicker"><span class="dot"></span>Replay</div>',
    '<div class="section-label">研究工作台 · 同图跨队接触前结构比较</div>':
        '<div class="section-label">Research workspace · cross-team pre-contact structure on one map</div>',
    '<div class="section-label">单场 / 单队辅助分析</div>':
        '<div class="section-label">Single match / single team aids</div>',
    '<div class="section-label">回合回放 · 把结论放回小地图与时间轴</div>':
        '<div class="section-label">Round replay · put the claim back on the minimap and timeline</div>',
    '<div class="section-label">本场战术结构 · 证据只对本场负责</div>':
        '<div class="section-label">Match tactical structure · this match only</div>',
    '<div class="section-label">系列证据 · 同队同图接触前样本</div>':
        '<div class="section-label">Series evidence · pre-contact samples, one team on one map</div>',
    '<div class="section-label">自动复述 · 每条都可回查</div>':
        '<div class="section-label">Auto debrief · every line traces back</div>',
    '<div class="workspace-step"><span>确定比较口径</span></div>':
        '<div class="workspace-step"><span>Set the comparison scope</span></div>',
    '<div class="workspace-step"><span>读取最强信号</span></div>':
        '<div class="workspace-step"><span>Read the strongest signal</span></div>',
    '<div class="workspace-step"><span>看分布与证据</span></div>':
        '<div class="workspace-step"><span>Check distribution and evidence</span></div>',
    '<div class="workspace-step"><span>回到原始回合</span></div>':
        '<div class="workspace-step"><span>Back to the original round</span></div>',
    "## V2 边界": "## V2 boundaries",
    "## 三阶段站位时间线": "## Three-stage position timeline",
    "## 核心：0:20 接触前开局结构": "## Core: pre-contact opening structure at 0:20",
    "## 逐回合路线矩阵": "## Round-by-round route matrix",
    "## 道具直接事件（有限证据）": "## Direct utility events (limited evidence)",
    "## 首杀转化": "## First-kill conversion",
    "## 首次交火证据": "## First contact evidence",
    "## {} · 本场客观摘要": "## {} · objective match summary",
    "### 交火证据索引": "### Contact evidence index",
    "### 同口径开局结构比较": "### Opening structures on one scope",
    "### 回合证据索引": "### Round evidence index",
    "### 样本边界": "### Sample boundaries",
    "### 系列证据摘要": "### Series evidence summary",
    "### 证据边界": "### Evidence boundaries",
    "### 重复出现的站位序列": "### Repeated position sequences",
    "### 首杀证据表": "### First-kill evidence table",
    "### 🎯 回合样本索引": "### 🎯 Round sample index",
    "### 📊 阵型证据表": "### 📊 Formation evidence table",
    "### {} · 可回放直接事件": "### {} · replayable direct events",
    "### {} 多回合位置观测": "### Multi-round position observations at {}",
    "### {}人数结构并列表": "### {} player-count structure, side by side",
    "**📦 公开 Showcase**": "**📦 Public showcase**",
    "📦 公开演示 · 8 Hz 轻量轨迹": "📦 Public demo · 8 Hz light trajectory",
    "EVENT FEED · 截至 {}": "EVENT FEED · up to {}",
    "EVENT FEED · 本回合事件总览": "EVENT FEED · full round overview",

    # ── Replay page ───────────────────────────────────────────────────
    "更换比赛": "Change match",
    "加载回放": "Load replay",
    "选择比赛": "Select match",
    "选择队伍 series": "Select team series",
    "选择比赛来源：研究工作台 profile → manifest 中的比赛。":
        "Match source: a research-workspace profile, then a match from its manifest.",
    "此 series 的比赛数据不包含在当前设备中。":
        "This series points at match data that is not on this machine.",
    "无法读取比赛 manifest。": "Could not read the match manifest.",
    "请先选择一个已验证比赛开始回放。": "Pick a verified match to start the replay.",
    "请先选择一个已验证比赛": "Pick a verified match first",
    "从研究工作台选证据行进入，或在本页手动选择比赛。":
        "Enter from an evidence row in the research workspace, or select a match here.",
    "请先进入'研究工作台'从证据行进入，或在本页手动选择比赛开始回放。":
        "Open an evidence row in the research workspace, or select a match on this page.",
    "当前为跨队证据回放": "Cross-team evidence replay",
    "手动选择": "Chosen manually",
    "此页面只用于复核已选中的具体比较证据回合。":
        "This page only replays the comparison evidence round you selected.",
    "当前回放来自研究工作台证据：{} vs {} · {}{}默认单场 Demo 与比较证据 bundle 是两个独立来源；当前页面只用于复核这条已选证据。":
        "Replaying research-workspace evidence: {} vs {} · {}{}The default match demo and the comparison "
        "evidence bundle are separate sources; this page only replays this one pick.",
    "当前回放手动选择：{} vs {} · {}。": "Manual replay: {} vs {} · {}.",
    "当前页面：{} vs {} · {} · 比较证据回放": "{} vs {} · {} · evidence replay",
    "当前页面：{} vs {} · {} · 手动回合回放": "{} vs {} · {} · manual round replay",
    "回合": "Round",
    "回合经济证据（冻结结束）": "Round economy evidence (freeze end)",
    "回合走势详情（可选）": "Round timeline detail (optional)",
    "本回合完整事件列表（可选）": "Full event list for this round (optional)",
    "加载公开 Showcase · {} vs {} · {}": "Load public showcase · {} vs {} · {}",
    "这是一个真实比赛的全事件轻量还原，用于快速体验回放交互。完整本地 V4 保留更高时基的轨迹；此演示不进入跨队研究结论。":
        "A full-event lightweight reduction of a real match, for trying the replay interaction. The local "
        "V4 corpus keeps a higher time base; this demo never feeds cross-team conclusions.",
    "连续播放": "Continuous playback",
    "在小地图下方播放、暂停或拖动时间轴": "Play, pause or scrub on the timeline below the map",
    "已进行时间（真实秒）": "Elapsed time (real seconds)",
    "战术图层": "Tactical layers",
    "移动轨迹": "Movement trails",
    "击杀位置": "Kill positions",
    "道具落点": "Utility landings",
    "选手名": "Player names",
    "显示全部普通道具事件": "Show all ordinary utility events",
    "长枪局的常规烟、闪、雷默认隐藏；打开后可查看完整投掷事件。":
        "Routine smokes, flashes and grenades in gun rounds are hidden by default; turn this on for the full throw list.",
    "普通道具已隐藏": "ordinary utility hidden",
    "含关键落点烟雾": "key smoke landings included",
    "含全部道具事件": "all utility events included",
    "播放器显示正向进度与本回合总时长；比赛时钟从 1:55 倒计时，下包后切换为 40 秒炸弹时钟。时间按实际比赛时基 {} tick/s 换算。黄色 = T 方，蓝色 = CT 方；底部回合条严格按获胜阵营着色。道具图层仅用于回放定位，不把常规投掷数量当成效率结论。":
        "The player shows elapsed progress and the round length. The match clock counts down from 1:55 "
        "and switches to a 40 s bomb clock after the plant. Time is converted using the real {} tick/s "
        "base. Yellow = T, blue = CT; the round rail is coloured strictly by winning side. Utility "
        "layers are for locating events, not for scoring throw efficiency.",
    "时间从冻结阶段结束后开始，按实际比赛时基 {} tick/s 换算为真实经过秒数。黄色 = T 方，蓝色 = CT 方，红叉 = 被击杀者；空心圆 = 道具最终落点。轨迹显示当前时刻前 8 秒。道具图层仅用于回放定位，不把常规投掷数量当成效率结论。":
        "Time starts after the freeze phase and is converted to elapsed seconds using the real {} tick/s "
        "base. Yellow = T, blue = CT, red cross = victim; hollow circle = final utility landing. Trails "
        "cover the 8 s before the current moment. Utility layers are for locating events, not for scoring "
        "throw efficiency.",
    "地图坐标、击杀、选手轨迹和道具落点均来自绑定的 Demo。":
        "Map coordinates, kills, player trails and utility landings all come from the bound demo.",
    "地图坐标、击杀、选手轨迹和道具落点均来自本场 demo，不推及战队长期习惯。":
        "Map coordinates, kills, player trails and utility landings come from this demo only; they do not "
        "extend to long-term team habits.",
    "阶梯线只表示双方存活人数；菱形、下包、拆包和爆炸均来自本回合 Demo 事件，不是胜率模型。点击事件节点可把回放跳到对应时刻。":
        "The step line is alive-player count only; diamonds, plants, defuses and detonations come from this "
        "round's demo events and are not a win-probability model. Click an event node to jump the replay "
        "to that moment.",
    "回合证据：无": "Round evidence: none",
    "跳到 1:00；可在播放器时间轴继续核对 0:20 与 0:40。":
        "Jumps to 1:00; use the player timeline to check 0:20 and 0:40 as well.",
    "将跳到 R{} 的 {}；可在播放器时间轴继续逐秒核对人员移动，而不是只看这三个采样点。":
        "Jumps to {} in R{}; keep scrubbing the player timeline second by second instead of trusting these "
        "three samples.",
    "查看 {} 个回合证据": "Show {} round evidence",
    "打开交火回放": "Open contact replay",
    "打开回放": "Open replay",
    "回看 R{}": "Review R{}",
    "回看报告证据": "Review report evidence",
    "回看矩阵回合": "Review matrix round",
    "回看首次交火": "Review first contact",
    "选择一条回合证据": "Select one round evidence row",
    "打开这条回合证据": "Open this round evidence",
    "这条记录没有找到对应的本地 bundle，保留索引但不伪造回放入口。":
        "No local bundle found for this row; the index entry stays, the replay entry does not.",
    "最终比分已校验：{} {} : {}。本报告只覆盖 {}。":
        "Final score verified: {} {} : {}. This report covers {} only.",

    # ── Economy / inventory ───────────────────────────────────────────
    "经济状态": "Economy state",
    "经济标签描述冻结结束时的装备证据，不等于购买意图或默认战术。当前观察秒数：{} 秒（{}时取样时刻为冻结后 {} 秒）。":
        "Economy labels describe loadout evidence at freeze end; they are not purchase intent or a default "
        "tactic. Current observation window: {} s (for {}, the sample point is {} s after freeze end).",
    "这是冻结结束时的可观测装备与账户余额快照。它支持复核经济标签，但不单独证明队伍的购买意图。":
        "Observable loadout and cash snapshot at freeze end. It lets you re-check the economy label; it does "
        "not prove purchase intent on its own.",
    "当前回合无冻结结束快照数据。": "No freeze-end snapshot for this round.",
    "选手": "Player",
    "装备": "Loadout",
    "装备价值": "Loadout value",
    "护甲": "Armor",
    "头盔": "Helmet",
    "拆包器": "Defuse kit",
    "余额": "Cash",
    "仅剩近战": "melee only",
    "手枪局": "Pistol round",
    "全起": "Full buy",
    "半起": "Half buy",
    "刚枪": "Force buy",
    "经济局": "Eco",
    "混合 / 英雄枪": "Mixed / hero buy",
    "不确定": "Uncertain",
}

ENGLISH_CATALOG.update(PART_TWO)
ENGLISH_CATALOG.update(PART_THREE)
ENGLISH_CATALOG.update(PART_FOUR)
ENGLISH_CATALOG.update(PART_FIVE)

__all__ = ["ENGLISH_CATALOG", "LABEL_CATALOG", "PLAYER_CATALOG"]
