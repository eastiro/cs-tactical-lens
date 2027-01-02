export type Lang = 'zh' | 'en';
export type Dust2Tab = 'packages' | 'tells';
export type TellCategory = 'all' | 'utility' | 'positioning' | 'combo' | 'context';

export interface Dust2Anchor {
  id: string;
  type: 'smoke' | 'molotov' | 'flash';
  label_zh: string;
  label_en: string;
  x: number;
  y: number;
  region: string;
  stage?: 'upstream' | 'execute';
}

export interface Dust2FamilyMeta {
  id: string;
  zh: string;
  en: string;
  site: string;
  count: number;
  committed_count: number;
}

export interface Dust2TeamStat {
  team: string;
  matches: number;
  t_rounds: number;
}

export interface Dust2Summary {
  map: string;
  map_label: string;
  match_count: number;
  round_count: number;
  t_round_count: number;
  grenade_count: number;
  execute_burst_count: number;
  committed_execute_count: number;
  long_ctrl_count: number;
  mid_default_count: number;
  events: { event: string; matches: number }[];
  teams: Dust2TeamStat[];
  families: Dust2FamilyMeta[];
  anchors: Dust2Anchor[];
  navmesh_zh: Record<string, string>;
}

export interface PackageUtilityItem {
  type: 'smoke' | 'molotov' | 'flash';
  t: number;
  land: number;
  x: number;
  y: number;
  fromX: number;
  fromY: number;
  thrower: string;
  node_id: string;
  label_zh: string;
  label_en: string;
  region: string;
}

export interface PackageExampleRound {
  id: string;
  match_key: string;
  event: string;
  team: string;
  opponent: string;
  round: number;
  t_start: number;
  replay_start: number;
  t_won: boolean;
  committed: boolean;
  bomb_site: string | null;
  econ_tier: string;
  variant_id: string;
  sig_zh: string;
  sig_en: string;
  utilities: PackageUtilityItem[];
}

export interface PackageVariant {
  id: string;
  label_zh: string;
  label_en: string;
  count: number;
  committed_count: number;
  match_count: number;
  share: number;
  win_rate: number;
  plant_rate: number;
  median_t: number;
  top_nodes: string[];
  small_sample: boolean;
}

export interface RawComboItem {
  sig_id: string;
  sig_zh: string;
  sig_en: string;
  count: number;
}

export interface Dust2Package {
  key: string;
  family: string;
  family_zh: string;
  family_en: string;
  site: string;
  sig_id: string;
  sig_zh: string;
  sig_en: string;
  sig_nodes: string[];
  count: number;
  committed_count: number;
  match_count: number;
  total_t_rounds: number;
  team_match_count: number;
  share_of_execs: number;
  map_share_of_execs: number;
  win_rate: number;
  plant_rate: number;
  avg_smokes: number;
  avg_molotovs: number;
  avg_flashes: number;
  median_t: number;
  lift_vs_map: number;
  small_sample: boolean;
  variants: PackageVariant[];
  top_combos: RawComboItem[];
  examples: PackageExampleRound[];
}

export interface PackagesResponse {
  team: string;
  available_teams: string[];
  total: number;
  items: Dust2Package[];
}

export interface TellExampleRef {
  match_key: string;
  event: string;
  team: string;
  opponent: string;
  round: number;
  t_anchor: number;
  replay_start: number;
  actual: string;
}

export interface TellFateRates {
  a_soon: number;
  dry_hit_a: number;
  b_soon: number;
  dry_hit_b: number;
  later_exec: number;
  default_end: number;
  save_time: number;
}

export interface TellABSplit {
  a_count: number;
  b_count: number;
  n_exec: number;
  a_rate: number;
  b_rate: number;
}

export interface TellRow {
  feature: string;
  category: Exclude<TellCategory, 'all'>;
  label_zh: string;
  label_en: string;
  triggered: number;
  freq_rate?: number;
  is_routine_default?: boolean;
  fate_rates?: TellFateRates;
  ab_split?: TellABSplit;
  tp: number;
  fp: number;
  precision: number;
  recall: number;
  baseline: number;
  lift: number;
  match_count: number;
  lomo_precision: number;
  lomo_min_precision: number;
  small_sample: boolean;
  hit_examples: TellExampleRef[];
  fp_examples: TellExampleRef[];
}

export interface TellTargetData {
  id: string;
  label_zh: string;
  label_en: string;
  n_samples: number;
  n_positives: number;
  baseline: number;
  grouped_5fold_auc: number | null;
  tells: TellRow[];
}

export interface TellAuditPolicy {
  window_start_offset: number;
  window_end_offset: number;
  lead_gap_seconds: number;
  lookback_seconds: number;
  included_utility_zh: string[];
  included_utility_en: string[];
  excluded_utility_zh: string[];
  excluded_utility_en: string[];
}

export interface TellsResponse {
  team: string;
  available_teams: { team: string; n_matches: number; n_exec_positives: number }[];
  n_samples: number;
  n_exec_positives: number;
  n_matches: number;
  lead_gap_seconds: number;
  lookback_seconds: number;
  overall_fate_rates?: TellFateRates;
  ab_baseline?: { a_rate: number; b_rate: number; n_exec: number };
  audit_policy: TellAuditPolicy;
  available_targets: { id: string; label_zh: string; label_en: string; n_positives: number }[];
  selected: TellTargetData;
}

export interface ReplayOpenContext {
  matchKey: string;
  round: number;
  startSecond: number;
  anchorSecond: number;
  title: string;
  subtitle: string;
}

export interface ReplayRosterPlayer {
  name: string;
  team: string;
  side: 'T' | 'CT';
  armor: number;
  has_helmet: boolean;
  has_defuser: boolean;
  equip_value: number;
  cash_after_buy: number;
  primary_weapon: string;
  start_grenades: string[];
  death_t: number | null;
}

export interface TellZoneBox {
  id: string;
  label_zh: string;
  label_en: string;
  x0: number;
  y0: number;
  x1: number;
  y1: number;
  cx: number;
  cy: number;
}

export interface TellPlayerDot {
  x: number;
  y: number;
  player: string;
  zone: string;
  in_focus: boolean;
  round: number;
}

export interface TellUtilArc {
  type: 'smoke' | 'molotov' | 'flash' | 'he' | 'decoy';
  fromX: number;
  fromY: number;
  x: number;
  y: number;
  anchor_id: string;
  round: number;
}

export interface TellVisualResponse {
  target: string;
  target_site: 'A' | 'B';
  feature: string;
  zones: TellZoneBox[];
  anchors: { id: string; type: string; label_zh: string; label_en: string; x: number; y: number }[];
  tp_points: TellPlayerDot[];
  tp_arcs: TellUtilArc[];
  fp_points: TellPlayerDot[];
  fp_arcs: TellUtilArc[];
}
