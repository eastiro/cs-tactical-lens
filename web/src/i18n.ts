import type { EconomyKey, Lang } from './types';

export const ECONOMY_ORDER: EconomyKey[] = ['all', 'full_buy', 'half_buy', 'force_buy', 'eco', 'pistol'];

const ECON_LABELS: Record<Lang, Record<string, string>> = {
  zh: {
    all: '全部经济',
    full_buy: '全起',
    half_buy: '半起',
    force_buy: '刚枪',
    eco: 'Eco',
    pistol: '手枪局',
    mixed: '混合',
    unknown: '未知',
  },
  en: {
    all: 'All buys',
    full_buy: 'Full buy',
    half_buy: 'Half buy',
    force_buy: 'Force buy',
    eco: 'Eco',
    pistol: 'Pistol',
    mixed: 'Mixed',
    unknown: 'Unknown',
  },
};

const ZONE_LABELS: Record<Lang, Record<string, string>> = {
  zh: { A: 'A 区', B: 'B 区', MID: '中路', OTHER: '出生点', MIXED: '分散' },
  en: { A: 'A', B: 'B', MID: 'Mid', OTHER: 'Spawn', MIXED: 'Split' },
};

const UTIL_LABELS: Record<Lang, Record<string, string>> = {
  zh: { he: '高爆雷', molotov: '燃烧弹', flash: '闪光弹', smoke: '烟雾弹', decoy: '诱饵弹' },
  en: { he: 'HE', molotov: 'Molotov', flash: 'Flash', smoke: 'Smoke', decoy: 'Decoy' },
};

export function econLabel(key: string, lang: Lang): string {
  return ECON_LABELS[lang][key] ?? key;
}

export function zoneLabel(zone: string, lang: Lang): string {
  return ZONE_LABELS[lang][zone] ?? zone;
}

export function utilLabel(type: string, lang: Lang): string {
  return UTIL_LABELS[lang][type] ?? type;
}

export function formatSetup(a: number, b: number, mid: number, spawn: number, lang: Lang): string {
  const parts: string[] = [];
  if (a > 0) parts.push(`${a}A`);
  if (b > 0) parts.push(`${b}B`);
  if (mid > 0) parts.push(lang === 'zh' ? `${mid}中` : `${mid} Mid`);
  if (spawn > 0) parts.push(lang === 'zh' ? `${spawn}出生` : `${spawn} Spawn`);
  return parts.length ? parts.join(' · ') : '—';
}

export function fmtSec(value: number | null | undefined, digits = 1): string {
  if (value == null || Number.isNaN(value)) return '—';
  return `${value.toFixed(digits)}s`;
}

export function fmtClock(sec: number, decimals = false): string {
  const v = Math.max(0, sec);
  const m = Math.floor(v / 60);
  const s = v - m * 60;
  return `${m}:${decimals ? s.toFixed(2).padStart(5, '0') : String(Math.floor(s)).padStart(2, '0')}`;
}

export const UI_TEXT = {
  zh: {
    brand: 'CS Tactical Lens',
    tabPlaybook: '开局地图',
    tabMatches: '比赛复盘',
    tabTeams: '战队矩阵',
    map: '地图',
    team: '队伍',
    compare: '叠加对比',
    noCompare: '不对比',
    side: '阵营',
    matchesUnit: '场',
    roundsUnit: '回合',
    fewSamples: '样本少',
    topSetups: '常见开局',
    showMoreSetups: '展开其余 {n} 种开局',
    collapseSetups: '收起长尾开局',
    matchingRounds: '相关回合',
    clearFilter: '清除筛选',
    allZones: '全部区域',
    firstContact: '首交火',
    watchReplay: '回放',
    noRounds: '当前筛选下没有有效开局回合。',
    medianContact: '中位首交火',
    sampleRounds: '有效回合',
    hintClickZone: '点击地图上的区域气泡，或点击右侧开局卡片即可筛选对应回合。',
    hintDoubleLayer: '琥珀色 = {a}，灰蓝色 = {b}；位置取自首次交火前 12–20s 存活坐标。',
    searchMatches: '搜索队名 / 对手 / 地图 / 赛事',
    allMaps: '全部地图',
    showcaseTag: '公开演示',
    play: '播放',
    pause: '暂停',
    layerTrails: '轨迹',
    layerKills: '击杀',
    layerUtility: '道具',
    layerNames: '名字',
    tabTimeline: '回合事件',
    tabDebrief: '本场速览',
    tabEconomy: '经济快照',
    firstKillConv: '首杀转化',
    contactIndex: '全回合首交火（T + CT）',
    utilityImpact: '道具直接效果',
    roundCol: '回合',
    halfCol: '半场',
    timeCol: '时间',
    duelCol: '击杀 → 被杀',
    areaCol: '位置',
    winnerCol: '回合胜方',
    throwsCol: '投掷',
    directCol: '命中',
    dmgCol: '伤害',
    flashAstCol: '闪助',
    playerCol: '选手',
    gearCol: '装备',
    valueCol: '价值',
    armorCol: '甲/头/钳',
    cashCol: '余额',
    totalEq: '总装备',
    dead: '阵亡',
    clockRound: '回合',
    clockBomb: '炸弹',
    shortcuts: '空格播停 · ←/→ ±1s · [/] 切回合',
    emptyEvents: '本回合暂无击杀或炸弹事件。',
    noEconomy: '当前比赛未包含冻结结束经济快照。',
    matrixTitle: '24 队 × 7 图样本覆盖',
    matrixSub: '点击任意有数据的格子，直接跳到该队该图的开局地图。',
    teamCol: '队伍',
    totalCol: '合计',
    loading: '加载中…',
    noData: '暂无数据',
    killed: '击杀',
    planted: '下包',
    defused: '拆包',
    detonated: '炸弹爆炸',
  },
  en: {
    brand: 'CS Tactical Lens',
    tabPlaybook: 'Playbook',
    tabMatches: 'Matches',
    tabTeams: 'Teams',
    map: 'Map',
    team: 'Team',
    compare: 'Compare',
    noCompare: 'None',
    side: 'Side',
    matchesUnit: 'm',
    roundsUnit: 'rds',
    fewSamples: 'Low n',
    topSetups: 'Top openings',
    showMoreSetups: 'Show {n} more setups',
    collapseSetups: 'Hide rare setups',
    matchingRounds: 'Rounds',
    clearFilter: 'Clear',
    allZones: 'All zones',
    firstContact: '1st contact',
    watchReplay: 'Replay',
    noRounds: 'No valid pre-contact rounds match this filter.',
    medianContact: 'Median contact',
    sampleRounds: 'Valid rounds',
    hintClickZone: 'Click a zone bubble on the radar or a setup card to filter matching rounds.',
    hintDoubleLayer: 'Amber = {a}, blue = {b}. Positions sampled 12–20 s pre-contact.',
    searchMatches: 'Search team / opponent / map / event',
    allMaps: 'All maps',
    showcaseTag: 'Showcase',
    play: 'Play',
    pause: 'Pause',
    layerTrails: 'Trails',
    layerKills: 'Kills',
    layerUtility: 'Utility',
    layerNames: 'Names',
    tabTimeline: 'Events',
    tabDebrief: 'Match summary',
    tabEconomy: 'Economy',
    firstKillConv: 'Opening kill conversion',
    contactIndex: 'First contact by round (T + CT)',
    utilityImpact: 'Direct utility impact',
    roundCol: 'Rd',
    halfCol: 'Side',
    timeCol: 'Time',
    duelCol: 'Kill → Victim',
    areaCol: 'Location',
    winnerCol: 'Winner',
    throwsCol: 'Thrown',
    directCol: 'Hit',
    dmgCol: 'Dmg',
    flashAstCol: 'Flash ast',
    playerCol: 'Player',
    gearCol: 'Loadout',
    valueCol: 'Value',
    armorCol: 'A/H/K',
    cashCol: 'Cash',
    totalEq: 'Eq',
    dead: 'OUT',
    clockRound: 'Round',
    clockBomb: 'Bomb',
    shortcuts: 'Space play/pause · ←/→ ±1s · [/] round',
    emptyEvents: 'No kills or bomb events recorded in this round.',
    noEconomy: 'No freeze-end economy snapshot in this bundle.',
    matrixTitle: 'Team × map coverage matrix',
    matrixSub: 'Click any cell to open that team and map directly in Playbook.',
    teamCol: 'Team',
    totalCol: 'Total',
    loading: 'Loading…',
    noData: 'No data',
    killed: 'killed',
    planted: 'planted',
    defused: 'defused',
    detonated: 'C4 detonated',
  },
} as const;
