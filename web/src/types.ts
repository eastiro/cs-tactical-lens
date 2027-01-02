export type Lang = 'zh' | 'en';
export type TabId = 'playbook' | 'matches' | 'teams';
export type Side = 'T' | 'CT';
export type EconomyKey = 'all' | 'pistol' | 'full_buy' | 'half_buy' | 'force_buy' | 'eco';

export interface MapItem {
  id: string;
  label: string;
}

export interface MetaResponse {
  maps: MapItem[];
  teams: string[];
  profile_count: number;
  match_count: number;
  playable_count: number;
  has_showcase: boolean;
}

export interface TeamMatrixCell {
  matches: number;
  samples: number;
  profile_id: string;
}

export interface TeamMatrixRow {
  team: string;
  total_matches: number;
  total_samples: number;
  maps: Record<string, TeamMatrixCell>;
}

export interface MatrixResponse {
  maps: MapItem[];
  teams: TeamMatrixRow[];
}

export interface OpeningSetup {
  formation: string;
  count: number;
  share: number;
  matches: number;
  a: number;
  b: number;
  mid: number;
  spawn: number;
  median_contact: number | null;
}

export interface OpeningZone {
  zone: string;
  x: number;
  y: number;
  count: number;
  share: number;
}

export interface OpeningDot {
  x: number;
  y: number;
  player: string;
  area: string;
  area_zh: string;
  zone: string;
  round: number;
  match_key: string;
  formation: string;
  economy: string;
}

export interface OpeningRound {
  match_key: string;
  match_id: string;
  opponent: string;
  event: string;
  date: string;
  round: number;
  sample_second: number;
  contact_second: number | null;
  economy: string;
  formation: string;
  dominant_zone: string;
  a: number;
  b: number;
  mid: number;
  spawn: number;
  playable: boolean;
}

export interface TeamOpeningSlice {
  team: string;
  map: string;
  match_count: number;
  eligible_total: number;
  filtered_rounds: number;
  median_contact: number | null;
  economy_counts: Record<string, number>;
  setups: OpeningSetup[];
  zones: OpeningZone[];
  dots: OpeningDot[];
  rounds: OpeningRound[];
}

export interface PlaybookResponse {
  map: string;
  map_label: string;
  side: Side;
  economy: EconomyKey;
  available_teams: { team: string; matches: number; samples: number }[];
  primary: TeamOpeningSlice;
  compare: TeamOpeningSlice | null;
}

export interface MatchListItem {
  key: string;
  match_id: string;
  map: string;
  map_label: string;
  team_a: string;
  team_b: string;
  event: string;
  date: string;
  playable: boolean;
  is_showcase: boolean;
}

export interface MatchRoundMeta {
  round: number;
  winner: string;
  winning_side: string;
  score_a: number;
  score_b: number;
  reason: string;
  bomb_site: string | null;
  bomb_plant_seconds: number | null;
}

export interface MatchContactRow {
  round: number;
  side_a: string;
  seconds: number;
  killer: string;
  victim: string;
  killer_team: string;
  killer_area: string;
  killer_area_zh: string;
  victim_area: string;
  victim_area_zh: string;
  winner: string;
}

export interface MatchSummaryResponse {
  match_key: string;
  map: string;
  map_label: string;
  team_a: string;
  team_b: string;
  score_a: number;
  score_b: number;
  winner: string;
  event: string;
  date: string;
  tickrate: number;
  is_showcase: boolean;
  rounds: MatchRoundMeta[];
  first_kills: { team: string; first_kills: number; entry_rate: number; median_seconds: number | null }[];
  conversion: { team: string; first_kills: number; converted: number; rate: number }[];
  contacts: MatchContactRow[];
  utility: {
    team: string;
    side: string;
    type: string;
    throws: number;
    direct_throws: number;
    damage: number;
    flash_assists: number;
  }[];
}

export interface ReplayPlayer {
  name: string;
  team: string;
  side: 'T' | 'CT';
  path: [number, number, number, number][]; // [t, x, y, hp]
}

export interface ReplayUtility {
  t: number;
  land: number;
  end: number | null;
  fromX: number;
  fromY: number;
  x: number;
  y: number;
  path: [number, number, number][];
  type: string;
  label: string;
  thrower: string;
}

export interface ReplayKill {
  t: number;
  x: number;
  y: number;
  attacker: string;
  attacker_side: string;
  victim: string;
  weapon: string;
  weapon_zh: string;
  weapon_en: string;
  first: boolean;
}

export interface ReplayBombEvent {
  t: number;
  event: string;
  player: string;
  team: string;
  site: string;
}

export interface LoadoutEvent {
  seconds: number;
  tick: number;
  player: string;
  team: string;
  side: 'T' | 'CT';
  inventory: string[];
  current_equip_value: number | null;
  armor: number | null;
  has_helmet: boolean;
  has_defuser: boolean;
  freeze_account: number | null;
}

export interface EconomyTeamSnapshot {
  team: string;
  side: string;
  label: string;
  label_zh: string;
  confidence: string;
  reason: string;
  players: {
    player: string;
    primary: string;
    other: string[];
    grenades: string[];
    equip_value: number | null;
    armor: number | null;
    helmet: boolean;
    defuser: boolean;
    cash_after: number | null;
  }[];
}

export interface RoundReplayResponse {
  match_key: string;
  map: string;
  round: number;
  winner: string;
  winning_side: string;
  maximum: number;
  roundClock: number;
  bombPlant: number | null;
  bombClock: number;
  players: ReplayPlayer[];
  utilities: ReplayUtility[];
  kills: ReplayKill[];
  bombEvents: ReplayBombEvent[];
  loadoutTimeline: { available: boolean; round: number; events: LoadoutEvent[] };
  hudRules: {
    skip: string[];
    primary: string[];
    secondary: string[];
    grenades: Record<string, [string, string]>;
  };
  curves: {
    t: [number, number][];
    ct: [number, number][];
    markers: { t: number; kind: string; actor: string; victim: string; actor_side: string; site: string }[];
  };
  economy: EconomyTeamSnapshot[];
}
