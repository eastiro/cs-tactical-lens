import type {
  MatchListItem,
  MatchSummaryResponse,
  MatrixResponse,
  MetaResponse,
  PlaybookResponse,
  RoundReplayResponse,
  Side,
  EconomyKey,
  Lang,
} from './types';

async function getJson<T>(url: string): Promise<T> {
  const res = await fetch(url);
  if (!res.ok) {
    const text = await res.text().catch(() => '');
    throw new Error(`${res.status}: ${text || res.statusText}`);
  }
  return res.json() as Promise<T>;
}

export function fetchMeta(): Promise<MetaResponse> {
  return getJson<MetaResponse>('/api/meta');
}

export function fetchMatrix(): Promise<MatrixResponse> {
  return getJson<MatrixResponse>('/api/matrix');
}

export function fetchPlaybook(params: {
  map: string;
  team: string;
  side: Side;
  economy: EconomyKey;
  compare?: string;
}): Promise<PlaybookResponse> {
  const q = new URLSearchParams({
    map: params.map,
    team: params.team,
    side: params.side,
    economy: params.economy,
  });
  if (params.compare) q.set('compare', params.compare);
  return getJson<PlaybookResponse>(`/api/playbook?${q.toString()}`);
}

export function fetchMatches(params: {
  q?: string;
  map?: string;
  playableOnly?: boolean;
}): Promise<{ total: number; items: MatchListItem[] }> {
  const q = new URLSearchParams({
    q: params.q ?? '',
    map: params.map ?? 'all',
    playable_only: String(params.playableOnly ?? true),
  });
  return getJson<{ total: number; items: MatchListItem[] }>(`/api/matches?${q.toString()}`);
}

export function fetchMatchSummary(matchKey: string): Promise<MatchSummaryResponse> {
  return getJson<MatchSummaryResponse>(`/api/matches/${encodeURIComponent(matchKey)}/summary`);
}

export function fetchRoundReplay(
  matchKey: string,
  roundNum: number,
  lang: Lang
): Promise<RoundReplayResponse> {
  return getJson<RoundReplayResponse>(
    `/api/matches/${encodeURIComponent(matchKey)}/rounds/${roundNum}?lang=${lang}`
  );
}

export function radarUrl(mapName: string): string {
  if (import.meta.env.VITE_STATIC_MODE === '1') {
    return `${import.meta.env.BASE_URL}maps/${mapName}.png`;
  }
  return `/api/maps/${mapName}.png`;
}
