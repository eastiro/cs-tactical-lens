"""Cached data-service layer backing the CS Tactical Lens FastAPI server.

Reuses all existing verified Python modules in ``src/`` without modifying or
reparsing any raw demo data.
"""

from __future__ import annotations

import json
import math
from functools import lru_cache
from pathlib import Path
from typing import Any

import pandas as pd

from src.analytics import first_kill_summary
from src.awpy_adapter import load_normalized_bundle
from src.economy import classify_team_economy
from src.loadout_timeline import loadout_payload_for_round
from src.map_geometry import game_to_radar, project_frame, radar_image_path
from src.match_catalog import MatchCatalogEntry, build_match_catalog, filter_match_catalog
from src.replay import entry_conversion_summary, round_kills, round_utility
from src.research_catalog import (
    ResearchProfile,
    canonical_team_key,
    discover_research_profiles,
)
from src.round_timeline import build_round_timeline, survivor_curves
from src.tactics import AREA_GROUP, AREA_LABEL, opening_contact_evidence, rounds_for_side
from src.utility_efficiency import utility_efficiency_summary, utility_outcomes
from src.weapons import (
    IGNORED_ITEMS,
    clean_item_name,
    hud_weapon_rules_payload,
    is_grenade,
    weapon_display_name,
    weapon_tier,
)

ROOT_DIR = Path(__file__).resolve().parents[1]
SERIES_DIR = ROOT_DIR / "data" / "series"
SHOWCASE_DIR = ROOT_DIR / "data" / "showcase" / "furia-falcons-mirage"
MAP_ASSETS_DIR = ROOT_DIR / "data" / "map_assets"

SHOWCASE_MATCH_ID = "showcase"
ECONOMY_KEYS = ("pistol", "full_buy", "half_buy", "force_buy", "eco")


def _safe_float(value: object) -> float | None:
    if value is None or pd.isna(value):
        return None
    num = float(value)
    return round(num, 3) if math.isfinite(num) else None


def _clean_date(value: object) -> str:
    if value is None or pd.isna(value):
        return ""
    text = str(value).strip()
    return "" if text.casefold() in {"", "nan", "nat", "none", "unknown"} else text


def _bundle_has_positions(path: Path) -> bool:
    return (path / "positions.csv").is_file() or (path / "positions.csv.gz").is_file()


@lru_cache(maxsize=1)
def get_profiles() -> tuple[ResearchProfile, ...]:
    return discover_research_profiles(SERIES_DIR, dedup_prefer_corpus=True)


@lru_cache(maxsize=1)
def _bundle_by_match_id() -> dict[str, Path]:
    mapping: dict[str, Path] = {}
    if SHOWCASE_DIR.is_dir() and _bundle_has_positions(SHOWCASE_DIR):
        mapping[SHOWCASE_MATCH_ID] = SHOWCASE_DIR
    for profile in get_profiles():
        try:
            raw = json.loads(profile.manifest_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        for entry in raw.get("matches", []):
            if not isinstance(entry, dict):
                continue
            mid = str(entry.get("id", "")).strip()
            bval = str(entry.get("bundle", "")).strip()
            if not mid or not bval:
                continue
            bundle = Path(bval.replace("\\", "/"))
            if not bundle.is_absolute():
                bundle = (profile.manifest_path.parent / bundle).resolve()
            if bundle.is_dir() and _bundle_has_positions(bundle):
                mapping[f"{mid}|{profile.map_name}"] = bundle
                mapping.setdefault(mid, bundle)
    return mapping


@lru_cache(maxsize=1)
def get_catalog_entries() -> tuple[MatchCatalogEntry, ...]:
    entries = list(build_match_catalog(get_profiles()))
    if SHOWCASE_DIR.is_dir() and _bundle_has_positions(SHOWCASE_DIR):
        try:
            meta = json.loads((SHOWCASE_DIR / "metadata.json").read_text(encoding="utf-8"))
            showcase = MatchCatalogEntry(
                match_key=SHOWCASE_MATCH_ID,
                match_id=SHOWCASE_MATCH_ID,
                map_name=str(meta.get("map_name", "de_mirage")),
                team_a=str(meta.get("team_a", "Furia")),
                team_b=str(meta.get("team_b", "Falcons")),
                event=str(meta.get("event", "IEM Cologne Major 2026")) + " (Showcase)",
                date=_clean_date(meta.get("date")),
                bundle_path=str(SHOWCASE_DIR),
                has_local_bundle=True,
                source_profile_ids=("showcase",),
            )
            entries.insert(0, showcase)
        except (OSError, json.JSONDecodeError):
            pass
    return tuple(entries)


@lru_cache(maxsize=24)
def _load_bundle(bundle_path: str):
    return load_normalized_bundle(Path(bundle_path))


@lru_cache(maxsize=64)
def _load_samples_df(series_dir: str) -> pd.DataFrame:
    path = Path(series_dir) / "precontact_opening_samples.csv"
    df = pd.read_csv(path)
    df["sample_eligible"] = df["sample_eligible"].astype(str).str.strip().str.lower().eq("true")
    return df


@lru_cache(maxsize=64)
def _opening_snapshot_cache(bundle_path: str) -> dict[tuple[str, str, int, int], tuple[dict[str, Any], ...]]:
    """Extract and cache opening positions for EVERY round of one match in a single pass.

    Previously ``_round_positions_at_second`` loaded and projected the full
    bundle through ``load_normalized_bundle`` (positions, damages, grenades,
    loadout events, etc.), which made dual-team comparisons feel sluggish on
    large 64-tick CSVs.  Reading only the required columns of ``positions.csv``
    once per match makes subsequent team/side/economy/compare switches near-instant.
    """
    bpath = Path(bundle_path)
    pos_path = bpath / "positions.csv"
    if not pos_path.is_file():
        pos_path = bpath / "positions.csv.gz"
    if not pos_path.is_file():
        return {}
    meta_path = bpath / "metadata.json"
    map_name = ""
    if meta_path.is_file():
        try:
            map_name = str(json.loads(meta_path.read_text(encoding="utf-8")).get("map_name", ""))
        except (OSError, json.JSONDecodeError):
            map_name = ""
    if not map_name:
        map_name = bpath.name

    df = pd.read_csv(
        pos_path,
        usecols=lambda c: c in {"round", "player", "team", "side", "seconds", "x", "y", "area", "health"},
    )
    # Keep only the opening window (<= 22 s) to shrink memory & sorting dramatically.
    df["seconds"] = pd.to_numeric(df["seconds"], errors="coerce")
    df = df.loc[df["seconds"].notna() & (df["seconds"] <= 22.0)].copy()
    if df.empty:
        return {}
    df["side"] = df["side"].astype(str).str.upper()
    df["team_key"] = df["team"].map(canonical_team_key)
    df["round"] = df["round"].astype(int)
    if "health" in df.columns:
        df["health"] = pd.to_numeric(df["health"], errors="coerce").fillna(100)
    else:
        df["health"] = 100
    df = df.sort_values("seconds")

    # Precompute snapshots at the three standard economy checkpoints (12, 15, 20 s).
    bucket: dict[tuple[str, str, int, int], tuple[dict[str, Any], ...]] = {}
    for sec in (12, 15, 20):
        sub = df.loc[df["seconds"] <= float(sec)]
        if sub.empty:
            continue
        latest = sub.groupby(["round", "player"], sort=False, as_index=False).tail(1)
        latest = latest.loc[latest["health"] > 0]
        if latest.empty:
            continue
        for (team_key, side, rnum), grp in latest.groupby(["team_key", "side", "round"], sort=False):
            items: list[dict[str, Any]] = []
            for row in grp.itertuples():
                rx, ry = game_to_radar(map_name, float(row.x), float(row.y))
                if not (0 <= rx <= 1024 and 0 <= ry <= 1024):
                    continue
                area = str(getattr(row, "area", "") or "")
                items.append({
                    "x": round(rx, 1),
                    "y": round(ry, 1),
                    "player": str(row.player),
                    "area": area,
                    "area_zh": AREA_LABEL.get(area, area),
                    "zone": AREA_GROUP.get(area, "OTHER"),
                    "round": int(rnum),
                })
            if items:
                bucket[(str(team_key), str(side), int(rnum), sec)] = tuple(items)
    return bucket


def _round_positions_at_second(
    bundle_path: str, team_key: str, side: str, round_num: int, sample_second: float
) -> tuple[dict[str, Any], ...]:
    cache = _opening_snapshot_cache(bundle_path)
    sec_key = 12 if sample_second <= 12.5 else 15 if sample_second <= 16.0 else 20
    return cache.get((team_key, side, int(round_num), sec_key), ())


def get_meta() -> dict[str, Any]:
    profiles = get_profiles()
    maps = sorted({p.map_name for p in profiles})
    teams = sorted({p.team for p in profiles}, key=canonical_team_key)
    catalog = get_catalog_entries()
    return {
        "maps": [
            {"id": m, "label": m.replace("de_", "").title()}
            for m in maps
        ],
        "teams": teams,
        "profile_count": len(profiles),
        "match_count": sum(1 for e in catalog if e.match_id != SHOWCASE_MATCH_ID),
        "playable_count": sum(1 for e in catalog if e.has_local_bundle and e.match_id != SHOWCASE_MATCH_ID),
        "has_showcase": SHOWCASE_MATCH_ID in _bundle_by_match_id(),
    }


def get_team_matrix() -> dict[str, Any]:
    profiles = get_profiles()
    maps = sorted({p.map_name for p in profiles})
    team_map: dict[str, dict[str, Any]] = {}
    for p in profiles:
        trow = team_map.setdefault(p.team, {"team": p.team, "total_matches": 0, "total_samples": 0, "maps": {}})
        trow["total_matches"] += p.match_count
        trow["total_samples"] += p.eligible_samples
        trow["maps"][p.map_name] = {
            "matches": p.match_count,
            "samples": p.eligible_samples,
            "profile_id": p.profile_id,
        }
    teams = sorted(team_map.values(), key=lambda item: (-item["total_matches"], item["team"].casefold()))
    return {
        "maps": [{"id": m, "label": m.replace("de_", "").title()} for m in maps],
        "teams": teams,
    }


def list_matches(
    *,
    query: str = "",
    map_name: str = "all",
    team: str = "all",
    playable_only: bool = True,
) -> list[dict[str, Any]]:
    entries = filter_match_catalog(
        get_catalog_entries(),
        query=query,
        map_name=map_name,
        team=team,
        playable_only=playable_only,
    )
    return [
        {
            "key": e.match_key,
            "match_id": e.match_id,
            "map": e.map_name,
            "map_label": e.map_label,
            "team_a": e.team_a,
            "team_b": e.team_b,
            "event": e.event,
            "date": e.date,
            "playable": e.has_local_bundle,
            "is_showcase": e.match_id == SHOWCASE_MATCH_ID,
        }
        for e in entries
    ]


def _profile_for(team: str, map_name: str) -> ResearchProfile | None:
    wanted_team = canonical_team_key(team)
    wanted_map = map_name.casefold()
    for p in get_profiles():
        if canonical_team_key(p.team) == wanted_team and p.map_name.casefold() == wanted_map:
            return p
    return None


def _build_team_opening_slice(
    profile: ResearchProfile,
    side: str,
    economy: str,
    *,
    max_dot_rounds: int = 40,
) -> dict[str, Any]:
    df = _load_samples_df(str(profile.series_dir))
    side_df = df.loc[df["side"].eq(side) & df["sample_eligible"] & df["formation"].notna()].copy()

    economy_counts: dict[str, int] = {"all": int(len(side_df))}
    for key in ECONOMY_KEYS:
        if "economy_label" in side_df.columns:
            economy_counts[key] = int((side_df["economy_label"] == key).sum())
        else:
            economy_counts[key] = 0

    filtered = side_df
    if economy != "all" and "economy_label" in side_df.columns:
        filtered = side_df.loc[side_df["economy_label"] == economy].copy()

    total_rounds = int(len(filtered))
    bundle_map = _bundle_by_match_id()
    team_key = canonical_team_key(profile.team)

    setups: list[dict[str, Any]] = []
    if total_rounds > 0:
        grouped = (
            filtered.groupby("formation", as_index=False)
            .agg(
                count=("round", "size"),
                matches=("match_id", "nunique"),
                a=("A", "first"),
                b=("B", "first"),
                mid=("MID", "first"),
                spawn=("OTHER", "first"),
                median_contact=("contact_second", "median"),
            )
            .sort_values(["count", "matches", "formation"], ascending=[False, False, True])
        )
        for row in grouped.itertuples():
            setups.append({
                "formation": str(row.formation),
                "count": int(row.count),
                "share": round(int(row.count) / total_rounds, 4),
                "matches": int(row.matches),
                "a": int(row.a) if pd.notna(row.a) else 0,
                "b": int(row.b) if pd.notna(row.b) else 0,
                "mid": int(row.mid) if pd.notna(row.mid) else 0,
                "spawn": int(row.spawn) if pd.notna(row.spawn) else 0,
                "median_contact": _safe_float(row.median_contact),
            })

    rounds_out: list[dict[str, Any]] = []
    dots: list[dict[str, Any]] = []
    dot_round_budget = 0
    for row in filtered.sort_values(["match_id", "round"]).itertuples():
        mid = str(row.match_id)
        match_key = f"{mid}|{profile.map_name}"
        bpath = bundle_map.get(match_key) or bundle_map.get(mid)
        rnum = int(row.round)
        sample_sec = float(row.sample_second) if pd.notna(row.sample_second) else 20.0
        rounds_out.append({
            "match_key": match_key if match_key in bundle_map else mid,
            "match_id": mid,
            "opponent": str(row.opponent),
            "event": str(row.event),
            "date": _clean_date(row.date),
            "round": rnum,
            "sample_second": sample_sec,
            "contact_second": _safe_float(row.contact_second),
            "economy": str(getattr(row, "economy_label", "") or "unknown"),
            "formation": str(row.formation),
            "dominant_zone": str(getattr(row, "dominant_zone", "") or ""),
            "a": int(row.A) if pd.notna(row.A) else 0,
            "b": int(row.B) if pd.notna(row.B) else 0,
            "mid": int(row.MID) if pd.notna(row.MID) else 0,
            "spawn": int(row.OTHER) if pd.notna(row.OTHER) else 0,
            "playable": bpath is not None,
        })
        if bpath is not None and dot_round_budget < max_dot_rounds:
            pts = _round_positions_at_second(str(bpath), team_key, side, rnum, sample_sec)
            for pt in pts:
                dots.append({
                    **pt,
                    "match_key": match_key if match_key in bundle_map else mid,
                    "formation": str(row.formation),
                    "economy": str(getattr(row, "economy_label", "") or "unknown"),
                })
            dot_round_budget += 1

    # Aggregate zone centroids for crisp clickable bubbles on the radar.
    zones: list[dict[str, Any]] = []
    if dots:
        dot_df = pd.DataFrame(dots)
        total_dots = len(dot_df)
        for zone, zdf in dot_df.groupby("zone"):
            zones.append({
                "zone": str(zone),
                "x": round(float(zdf["x"].median()), 1),
                "y": round(float(zdf["y"].median()), 1),
                "count": int(len(zdf)),
                "share": round(len(zdf) / total_dots, 4),
            })
        zones.sort(key=lambda z: -z["count"])

    return {
        "team": profile.team,
        "map": profile.map_name,
        "match_count": profile.match_count,
        "eligible_total": profile.eligible_samples,
        "filtered_rounds": total_rounds,
        "median_contact": _safe_float(pd.to_numeric(filtered["contact_second"], errors="coerce").median()) if total_rounds else None,
        "economy_counts": economy_counts,
        "setups": setups,
        "zones": zones,
        "dots": dots,
        "rounds": rounds_out,
    }


def get_playbook(
    map_name: str,
    team: str,
    side: str = "T",
    economy: str = "all",
    compare_team: str | None = None,
) -> dict[str, Any]:
    norm_side = "CT" if str(side).upper() == "CT" else "T"
    norm_econ = economy if economy in ("all", *ECONOMY_KEYS) else "all"
    primary_prof = _profile_for(team, map_name)
    if primary_prof is None:
        raise KeyError(f"Profile not found for team={team!r} map={map_name!r}")
    available_teams = sorted(
        [
            {"team": p.team, "matches": p.match_count, "samples": p.eligible_samples}
            for p in get_profiles()
            if p.map_name.casefold() == map_name.casefold()
        ],
        key=lambda item: (-item["matches"], item["team"].casefold()),
    )
    result: dict[str, Any] = {
        "map": map_name,
        "map_label": map_name.replace("de_", "").title(),
        "side": norm_side,
        "economy": norm_econ,
        "available_teams": available_teams,
        "primary": _build_team_opening_slice(primary_prof, norm_side, norm_econ),
        "compare": None,
    }
    if compare_team and canonical_team_key(compare_team) != canonical_team_key(team):
        cmp_prof = _profile_for(compare_team, map_name)
        if cmp_prof is not None:
            result["compare"] = _build_team_opening_slice(cmp_prof, norm_side, norm_econ)
    return result


def resolve_bundle_path(match_key: str) -> Path:
    bundle_map = _bundle_by_match_id()
    if match_key in bundle_map:
        return bundle_map[match_key]
    raise KeyError(f"Match bundle not found: {match_key}")


def get_match_summary(match_key: str) -> dict[str, Any]:
    bundle = resolve_bundle_path(match_key)
    data = _load_bundle(str(bundle))
    final = data.rounds.iloc[-1]
    score_a = int(final.team_a_score)
    score_b = int(final.team_b_score)
    winner = data.team_a if score_a >= score_b else data.team_b

    rounds_out = []
    for r in data.rounds.itertuples():
        rounds_out.append({
            "round": int(r.round),
            "winner": str(r.winner),
            "winning_side": str(r.winning_side).upper(),
            "score_a": int(r.team_a_score),
            "score_b": int(r.team_b_score),
            "reason": str(getattr(r, "reason", "") or ""),
            "bomb_site": None if pd.isna(getattr(r, "bomb_site", pd.NA)) else str(getattr(r, "bomb_site")),
            "bomb_plant_seconds": _safe_float(getattr(r, "bomb_plant_seconds", pd.NA)),
        })

    # Full match (T + CT) first-contact evidence for both teams.
    fk_summary = first_kill_summary(data)
    fk_rows = [
        {
            "team": str(row.team),
            "first_kills": int(row.first_kills),
            "entry_rate": round(float(row.entry_rate), 4),
            "median_seconds": _safe_float(row.median_seconds),
        }
        for row in fk_summary.itertuples()
    ]
    conv = entry_conversion_summary(data)
    conv_rows = [
        {
            "team": str(row.team),
            "first_kills": int(row.first_kills),
            "converted": int(row.converted),
            "rate": round(float(row.conversion_rate), 4),
        }
        for row in conv.itertuples()
    ]

    contacts: list[dict[str, Any]] = []
    for side in ("T", "CT"):
        c_df = opening_contact_evidence(data, data.team_a, side)
        if c_df.empty:
            continue
        for row in c_df.itertuples():
            killer_area = str(row.killer_area or "")
            victim_area = str(row.victim_area or "")
            contacts.append({
                "round": int(row.round),
                "side_a": side,
                "seconds": _safe_float(row.seconds) or 0.0,
                "killer": str(row.killer),
                "victim": str(row.victim),
                "killer_team": str(row.killer_team),
                "killer_area": killer_area,
                "killer_area_zh": AREA_LABEL.get(killer_area, killer_area),
                "victim_area": victim_area,
                "victim_area_zh": AREA_LABEL.get(victim_area, victim_area),
                "winner": str(row.winner),
            })
    contacts.sort(key=lambda c: c["round"])

    # Utility direct damage / flash assists.
    util_df = utility_efficiency_summary(utility_outcomes(data))
    util_rows = [
        {
            "team": str(row.team),
            "side": str(row.side),
            "type": str(row.grenade_type),
            "throws": int(row.throws),
            "direct_throws": int(row.direct_event_throws),
            "damage": int(round(float(row.damage_health))),
            "flash_assists": int(row.flash_assists),
        }
        for row in util_df.itertuples()
    ]

    return {
        "match_key": match_key,
        "map": data.map_name,
        "map_label": data.map_name.replace("de_", "").title(),
        "team_a": data.team_a,
        "team_b": data.team_b,
        "score_a": score_a,
        "score_b": score_b,
        "winner": winner,
        "event": str(data.metadata.get("event", "")),
        "date": _clean_date(data.metadata.get("date")),
        "tickrate": int(data.metadata.get("tickrate", 64)),
        "is_showcase": bool(data.metadata.get("showcase", False)),
        "rounds": rounds_out,
        "first_kills": fk_rows,
        "conversion": conv_rows,
        "contacts": contacts,
        "utility": util_rows,
    }


def _economy_snapshot_for_round(data, round_num: int) -> list[dict[str, Any]]:
    if data.economy_snapshots.empty:
        return []
    snaps = data.economy_snapshots.loc[data.economy_snapshots["round"] == round_num]
    if snaps.empty:
        return []
    out: list[dict[str, Any]] = []
    for team_name in (data.team_a, data.team_b):
        team_snaps = snaps.loc[snaps["team"] == team_name]
        if team_snaps.empty:
            continue
        team_side = str(team_snaps["side"].iloc[0]).upper()
        team_side_rounds = rounds_for_side(data, team_name, team_side)
        econ = classify_team_economy(
            team_snaps,
            pistol_round=bool(team_side_rounds) and round_num == min(team_side_rounds),
        )
        players_out = []
        for _, ps in team_snaps.iterrows():
            try:
                raw_inv = json.loads(str(ps.get("inventory", "[]"))) if str(ps.get("inventory", "[]")).strip() else []
            except (json.JSONDecodeError, TypeError):
                raw_inv = []
            primary = ""
            grenades: list[str] = []
            other: list[str] = []
            for item in raw_inv:
                cleaned = clean_item_name(item)
                if not cleaned or cleaned in IGNORED_ITEMS:
                    continue
                if is_grenade(cleaned):
                    grenades.append(str(item))
                elif weapon_tier(cleaned) in {"rifle", "sniper", "smg_shotgun"}:
                    primary = str(item)
                else:
                    other.append(str(item))
            players_out.append({
                "player": str(ps.get("player", "")),
                "primary": primary,
                "other": other[:2],
                "grenades": grenades,
                "equip_value": int(ps["current_equip_value"]) if pd.notna(ps.get("current_equip_value")) else None,
                "armor": int(ps["armor"]) if pd.notna(ps.get("armor")) else None,
                "helmet": bool(ps.get("has_helmet")),
                "defuser": bool(ps.get("has_defuser")),
                "cash_after": int(ps["cash_after_buy"]) if pd.notna(ps.get("cash_after_buy")) else None,
            })
        out.append({
            "team": team_name,
            "side": team_side,
            "label": str(econ["label"]),
            "label_zh": str(econ["label_zh"]),
            "confidence": str(econ["confidence"]),
            "reason": str(econ["reason"]),
            "players": players_out,
        })
    return out


def get_round_replay(match_key: str, round_num: int, *, lang: str = "zh") -> dict[str, Any]:
    bundle = resolve_bundle_path(match_key)
    data = _load_bundle(str(bundle))
    english = lang == "en"
    rnum = int(round_num)
    if rnum not in set(data.rounds["round"].astype(int).tolist()):
        raise KeyError(f"Round {rnum} not in match {match_key}")

    positions = data.positions.loc[data.positions["round"] == rnum].sort_values("seconds").copy()
    positions["sample_bin"] = (positions["seconds"] * 16).round().astype(int)
    positions = positions.drop_duplicates(["player", "sample_bin"], keep="last")
    positions = project_frame(positions, data.map_name)

    players = []
    for player, rows in positions.groupby("player", sort=False):
        rows = rows.sort_values("seconds")
        first = rows.iloc[0]
        players.append({
            "name": str(player),
            "team": str(first.team),
            "side": str(first.side).upper(),
            "path": [
                [round(float(r.seconds), 3), round(float(r.radar_x), 1), round(float(r.radar_y), 1), int(r.health)]
                for r in rows.itertuples()
            ],
        })

    util_src = round_utility(data, rnum)
    util_rows = project_frame(util_src, data.map_name)
    util_origins = project_frame(util_src, data.map_name, x="throw_x", y="throw_y")
    if not util_rows.empty:
        util_rows["throw_radar_x"] = util_origins["radar_x"].to_numpy()
        util_rows["throw_radar_y"] = util_origins["radar_y"].to_numpy()

    utilities = []
    for row in util_rows.itertuples():
        throw_sec = float(row.seconds)
        land_val = getattr(row, "land_seconds", None)
        if land_val is None or pd.isna(land_val):
            dist = math.hypot(float(row.x) - float(row.throw_x), float(row.y) - float(row.throw_y))
            land_sec = throw_sec + min(2.5, max(0.35, dist / 900))
        else:
            land_sec = float(land_val)
        eff_end = getattr(row, "effect_end_seconds", None)
        traj = []
        raw_traj = getattr(row, "trajectory", None)
        if isinstance(raw_traj, str) and raw_traj:
            tdf = pd.DataFrame(json.loads(raw_traj), columns=["seconds", "x", "y"])
            tdf = project_frame(tdf, data.map_name)
            traj = [
                [round(float(pt.seconds), 3), round(float(pt.radar_x), 1), round(float(pt.radar_y), 1)]
                for pt in tdf.itertuples()
            ]
        utilities.append({
            "t": round(throw_sec, 3),
            "land": round(max(throw_sec, land_sec), 3),
            "end": None if eff_end is None or pd.isna(eff_end) else round(float(eff_end), 3),
            "fromX": round(float(row.throw_radar_x), 1),
            "fromY": round(float(row.throw_radar_y), 1),
            "x": round(float(row.radar_x), 1),
            "y": round(float(row.radar_y), 1),
            "path": traj,
            "type": str(row.grenade_type),
            "label": str(row.utility_label),
            "thrower": str(row.thrower),
        })

    kill_rows = round_kills(data, rnum).copy()
    kx = "victim_x" if "victim_x" in kill_rows else "x"
    ky = "victim_y" if "victim_y" in kill_rows else "y"
    kill_rows = project_frame(kill_rows, data.map_name, x=kx, y=ky)
    kills = [
        {
            "t": round(float(r.seconds), 3),
            "x": round(float(r.radar_x), 1),
            "y": round(float(r.radar_y), 1),
            "attacker": str(r.attacker),
            "attacker_side": str(getattr(r, "attacker_side", "")).upper(),
            "victim": str(r.victim),
            "weapon": str(r.weapon),
            "weapon_zh": weapon_display_name(str(r.weapon), english=False),
            "weapon_en": weapon_display_name(str(r.weapon), english=True),
            "first": bool(r.is_first_kill),
        }
        for r in kill_rows.itertuples()
    ]

    bomb_events = []
    if not data.bomb_events.empty:
        b_rows = data.bomb_events.loc[data.bomb_events["round"] == rnum].sort_values("seconds")
        for _, br in b_rows.iterrows():
            bomb_events.append({
                "t": round(float(br.seconds), 3),
                "event": str(br.event),
                "player": "" if pd.isna(br.get("player")) else str(br.get("player")),
                "team": "" if pd.isna(br.get("team")) else str(br.get("team")),
                "site": "" if pd.isna(br.get("bombsite")) else str(br.get("bombsite")),
            })

    event_secs = [u["land"] for u in utilities] + [k["t"] for k in kills] + [b["t"] for b in bomb_events]
    maximum = max(
        float(positions["seconds"].max()) if not positions.empty else 0.0,
        max(event_secs, default=0.0),
        10.0,
    )
    round_row = data.rounds.loc[data.rounds["round"] == rnum].iloc[0]
    plant_sec = round_row.get("bomb_plant_seconds")

    tl_events = build_round_timeline(data, rnum)
    t_curve, ct_curve = survivor_curves(tl_events, end_second=maximum)
    tl_markers = [
        {
            "t": round(e.seconds, 3),
            "kind": e.kind,
            "actor": e.actor,
            "victim": e.victim,
            "actor_side": e.actor_side,
            "site": e.site,
        }
        for e in tl_events
    ]

    return {
        "match_key": match_key,
        "map": data.map_name,
        "round": rnum,
        "winner": str(round_row.winner),
        "winning_side": str(round_row.winning_side).upper(),
        "maximum": round(maximum, 3),
        "roundClock": 115,
        "bombPlant": None if pd.isna(plant_sec) else round(float(plant_sec), 3),
        "bombClock": 40,
        "players": players,
        "utilities": utilities,
        "kills": kills,
        "bombEvents": bomb_events,
        "loadoutTimeline": loadout_payload_for_round(data.loadout_events, rnum),
        "hudRules": hud_weapon_rules_payload(english=english),
        "curves": {
            "t": [[round(t, 2), n] for t, n in t_curve],
            "ct": [[round(t, 2), n] for t, n in ct_curve],
            "markers": tl_markers,
        },
        "economy": _economy_snapshot_for_round(data, rnum),
    }


def get_radar_path(map_name: str) -> Path:
    return radar_image_path(map_name)
