import type { RoundReplayResponse } from './types';
import type {
  Dust2Package,
  Dust2Summary,
  Lang,
  PackagesResponse,
  ReplayRosterPlayer,
  TellRow,
  TellsResponse,
  TellVisualResponse,
} from './types_dust2';

const IS_STATIC = import.meta.env.VITE_STATIC_MODE === '1';
const STATIC_BASE = `${import.meta.env.BASE_URL}static-data`;

const GREN_LABEL_ZH: Record<string, string> = {
  smoke: '烟雾',
  flash: '闪光',
  he: '手雷',
  molotov: '燃烧瓶',
  decoy: '诱饵',
};

type EnrichedReplay = RoundReplayResponse & {
  event?: string;
  team_a?: string;
  team_b?: string;
  roster?: ReplayRosterPlayer[];
};

interface RawPackagesFile {
  __ALL__?: Dust2Package[];
  teams?: Record<string, Dust2Package[]>;
}

interface RawTellBucket {
  n_samples?: number;
  n_exec_positives?: number;
  n_matches?: number;
  overall_fate_rates?: TellsResponse['overall_fate_rates'];
  ab_baseline?: TellsResponse['ab_baseline'];
  targets?: Record<string, TellsResponse['selected']>;
}

interface RawTellsFile extends RawTellBucket {
  lead_gap_seconds?: number;
  lookback_seconds?: number;
  audit_policy?: TellsResponse['audit_policy'];
  teams?: Record<string, RawTellBucket>;
}

let cachedPackages: Promise<RawPackagesFile> | null = null;
let cachedTells: Promise<RawTellsFile> | null = null;
let cachedReplayManifest: Promise<Set<string>> | null = null;
const cachedTellVisualBundles = new Map<string, Promise<Record<string, TellVisualResponse>>>();

function teamSlug(team: string): string {
  if (team === '__ALL__') return 'all';
  return (
    team
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, '-')
      .replace(/^-+|-+$/g, '') || 'team'
  );
}

async function getJson<T>(url: string): Promise<T> {
  const res = await fetch(url);
  if (!res.ok) {
    const text = await res.text().catch(() => '');
    throw new Error(`${res.status}: ${text || res.statusText}`);
  }
  return res.json() as Promise<T>;
}

function loadStaticPackages(): Promise<RawPackagesFile> {
  if (!cachedPackages) {
    cachedPackages = getJson<RawPackagesFile>(`${STATIC_BASE}/packages.json`);
  }
  return cachedPackages;
}

function loadStaticTells(): Promise<RawTellsFile> {
  if (!cachedTells) {
    cachedTells = getJson<RawTellsFile>(`${STATIC_BASE}/tells.json`);
  }
  return cachedTells;
}

function loadStaticReplayManifest(): Promise<Set<string>> {
  if (!cachedReplayManifest) {
    cachedReplayManifest = getJson<string[]>(`${STATIC_BASE}/replays_manifest.json`).then(
      (keys) => new Set(keys)
    );
  }
  return cachedReplayManifest;
}

export function fetchDust2Summary(): Promise<Dust2Summary> {
  if (IS_STATIC) {
    return getJson<Dust2Summary>(`${STATIC_BASE}/summary.json`);
  }
  return getJson<Dust2Summary>('/api/dust2/summary');
}

export async function fetchDust2Packages(params: {
  team: string;
  family: string;
  site: string;
}): Promise<PackagesResponse> {
  if (IS_STATIC) {
    const raw = await loadStaticPackages();
    let items =
      params.team === '__ALL__' ? (raw.__ALL__ ?? []) : (raw.teams?.[params.team] ?? []);
    if (params.family !== 'all') {
      items = items.filter((x) => x.family === params.family);
    }
    if (params.site !== 'all') {
      items = items.filter((x) => x.site === params.site);
    }
    return {
      team: params.team,
      available_teams: Object.keys(raw.teams ?? {}).sort(),
      total: items.length,
      items,
    };
  }
  const q = new URLSearchParams({
    team: params.team,
    family: params.family,
    site: params.site,
  });
  return getJson<PackagesResponse>(`/api/dust2/packages?${q.toString()}`);
}

export async function fetchDust2Tells(target: string, team = '__ALL__'): Promise<TellsResponse> {
  if (IS_STATIC) {
    const raw = await loadStaticTells();
    const teamsMap = raw.teams ?? {};
    const bucket = team === '__ALL__' ? raw : teamsMap[team];
    if (!bucket) {
      throw new Error(`Unknown team: ${team}`);
    }
    const targets = bucket.targets ?? {};
    let resolvedTarget = target;
    if (!(resolvedTarget in targets)) {
      const keys = Object.keys(targets);
      if (keys.length === 0) throw new Error(`No tell targets for team=${team}`);
      resolvedTarget = keys[0];
    }
    const availableTeams = Object.entries(teamsMap)
      .map(([t, v]) => ({
        team: t,
        n_matches: v.n_matches ?? 0,
        n_exec_positives: v.n_exec_positives ?? 0,
      }))
      .sort((a, b) => b.n_matches - a.n_matches || a.team.localeCompare(b.team));

    return {
      team,
      available_teams: availableTeams,
      n_samples: bucket.n_samples ?? 0,
      n_exec_positives: bucket.n_exec_positives ?? 0,
      n_matches: bucket.n_matches ?? 0,
      lead_gap_seconds: raw.lead_gap_seconds ?? 8.0,
      lookback_seconds: raw.lookback_seconds ?? 28.0,
      overall_fate_rates: bucket.overall_fate_rates,
      ab_baseline: bucket.ab_baseline ?? { a_rate: 0.5, b_rate: 0.5, n_exec: 0 },
      audit_policy: raw.audit_policy as TellsResponse['audit_policy'],
      available_targets: Object.entries(targets).map(([id, v]) => ({
        id,
        label_zh: v.label_zh,
        label_en: v.label_en,
        n_positives: v.n_positives,
      })),
      selected: targets[resolvedTarget],
    };
  }
  const q = new URLSearchParams({ target, team });
  return getJson<TellsResponse>(`/api/dust2/tells?${q.toString()}`);
}

export async function fetchDust2TellVisual(
  target: string,
  feature: string,
  team = '__ALL__'
): Promise<TellVisualResponse> {
  if (IS_STATIC) {
    const key = `${teamSlug(team)}__${target}`;
    let p = cachedTellVisualBundles.get(key);
    if (!p) {
      p = getJson<Record<string, TellVisualResponse>>(
        `${STATIC_BASE}/tell_visuals/${key}.json`
      );
      cachedTellVisualBundles.set(key, p);
    }
    const bundle = await p;
    const hit = bundle[feature];
    if (hit) return hit;
    // Graceful empty fallback if a rare team feature wasn't cached
    return {
      target,
      target_site: target.startsWith('SITE_A') || target.startsWith('A_') ? 'A' : 'B',
      feature,
      zones: [],
      anchors: [],
      tp_points: [],
      tp_arcs: [],
      fp_points: [],
      fp_arcs: [],
    };
  }
  const q = new URLSearchParams({ target, feature, team });
  return getJson<TellVisualResponse>(`/api/dust2/tell-visual?${q.toString()}`);
}

export async function fetchDust2Replay(
  matchKey: string,
  roundNum: number,
  lang: Lang
): Promise<EnrichedReplay> {
  if (IS_STATIC) {
    const id = `${matchKey}__r${roundNum}`;
    const manifest = await loadStaticReplayManifest();
    if (!manifest.has(id)) {
      const msg =
        lang === 'zh'
          ? `在线静态演示版预置了 ${manifest.size} 个代表性证据回放（覆盖全部爆弹大类/变体及高区分度前兆的命中与误报局）。该回合暂未打包进在线演示，克隆仓库并本地启动 uvicorn 即可浏览全部 98 场 / 2,103 回合。`
          : `This static GitHub Pages demo bundles ${manifest.size} curated replays (covering all archetypes, variants, and top tell TP/FP examples). Run the repo locally with uvicorn to inspect all 98 matches / 2,103 rounds.`;
      throw new Error(msg);
    }
    const data = await getJson<EnrichedReplay>(`${STATIC_BASE}/replays/${encodeURIComponent(id)}.json`);
    return {
      ...data,
      utilities: data.utilities.map((u) => ({
        ...u,
        label: lang === 'zh' ? (GREN_LABEL_ZH[u.type] ?? u.type.toUpperCase()) : u.type.toUpperCase(),
      })),
    };
  }
  return getJson<EnrichedReplay>(
    `/api/dust2/replay/${encodeURIComponent(matchKey)}/${roundNum}?lang=${lang}`
  );
}

// Keep type re-export check harmless if unused
export type { TellRow };
