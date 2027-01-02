import type { Lang, PackagesResponse, Dust2Summary, ReplayRosterPlayer, TellsResponse, TellVisualResponse } from './types_dust2';
import type { RoundReplayResponse } from './types';

async function getJson<T>(url: string): Promise<T> {
  const res = await fetch(url);
  if (!res.ok) {
    const text = await res.text().catch(() => '');
    throw new Error(`${res.status}: ${text || res.statusText}`);
  }
  return res.json() as Promise<T>;
}

export function fetchDust2Summary(): Promise<Dust2Summary> {
  return getJson<Dust2Summary>('/api/dust2/summary');
}

export function fetchDust2Packages(params: {
  team: string;
  family: string;
  site: string;
}): Promise<PackagesResponse> {
  const q = new URLSearchParams({
    team: params.team,
    family: params.family,
    site: params.site,
  });
  return getJson<PackagesResponse>(`/api/dust2/packages?${q.toString()}`);
}

export function fetchDust2Tells(target: string, team = '__ALL__'): Promise<TellsResponse> {
  const q = new URLSearchParams({ target, team });
  return getJson<TellsResponse>(`/api/dust2/tells?${q.toString()}`);
}

export function fetchDust2TellVisual(
  target: string,
  feature: string,
  team = '__ALL__'
): Promise<TellVisualResponse> {
  const q = new URLSearchParams({ target, feature, team });
  return getJson<TellVisualResponse>(`/api/dust2/tell-visual?${q.toString()}`);
}

export function fetchDust2Replay(
  matchKey: string,
  roundNum: number,
  lang: Lang
): Promise<RoundReplayResponse & { event?: string; team_a?: string; team_b?: string; roster?: ReplayRosterPlayer[] }> {
  return getJson(`/api/dust2/replay/${encodeURIComponent(matchKey)}/${roundNum}?lang=${lang}`);
}
