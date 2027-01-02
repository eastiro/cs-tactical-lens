"""Fast LRU-cached service serving the de_dust2 execute index and 4 Hz evidence replays."""

from __future__ import annotations

import json
import math
from functools import lru_cache
from pathlib import Path
from typing import Any

import pandas as pd

from src.dust2_executes.catalog import ALL_ANCHORS, NAVMESH_ZH, UPSTREAM_AREA_TO_ZONE
from src.dust2_executes.engine import (
    LEAD_GAP_SECONDS,
    LOOKBACK_END_SECONDS,
    MAP_NAME,
    world_to_radar,
)
from src.weapons import hud_weapon_rules_payload, weapon_display_name

ROOT_DIR = Path(__file__).resolve().parents[1]
COMPACT_DIR = ROOT_DIR / "data" / "dust2_compact"
INDEX_DIR = ROOT_DIR / "data" / "dust2_index"

_GREN_LABEL_ZH = {
    "smoke": "烟雾",
    "flash": "闪光",
    "he": "手雷",
    "molotov": "燃烧瓶",
    "decoy": "诱饵",
}


def _safe_float(v: object) -> float | None:
    if v is None or pd.isna(v):
        return None
    f = float(v)
    return round(f, 3) if math.isfinite(f) else None


# Measured p10-p90 T-side radar bounds (0..1024) for upstream staging zones
_STAGING_ZONES: dict[str, dict[str, Any]] = {
    "B_TUN_UP": {"label_zh": "B二/洞外集结区", "label_en": "Upper Tunnel", "x0": 112, "y0": 421, "x1": 293, "y1": 642, "cx": 190, "cy": 504},
    "LOWER_UP": {"label_zh": "B1下洞", "label_en": "Lower Tunnel", "x0": 317, "y0": 395, "x1": 436, "y1": 436, "cx": 384, "cy": 418},
    "MID_UP": {"label_zh": "中路/匪口", "label_en": "Mid / Top Mid", "x0": 441, "y0": 338, "x1": 547, "y1": 847, "cx": 483, "cy": 571},
    "SHORT_UP": {"label_zh": "A小平台/楼梯", "label_en": "Catwalk / Stairs", "x0": 521, "y0": 331, "x1": 657, "y1": 481, "cx": 586, "cy": 404},
    "LONG_UP": {"label_zh": "A大/A门外", "label_en": "Long / Doors", "x0": 601, "y0": 373, "x1": 872, "y1": 808, "cx": 723, "cy": 612},
}

_TELL_VISUAL_SPEC: dict[str, dict[str, Any]] = {
    "util_sm_long_corner": {"zones": [], "anchors": ["sm_long_corner"]},
    "util_sm_xbox": {"zones": [], "anchors": ["sm_xbox"]},
    "util_sm_mid_doors": {"zones": [], "anchors": ["sm_mid_doors"]},
    "util_mol_catwalk": {"zones": [], "anchors": ["mol_catwalk"]},
    "util_mol_short_stairs": {"zones": [], "anchors": ["mol_short_stairs"]},
    "util_mol_lower_tun": {"zones": [], "anchors": ["mol_lower_tun"]},
    "util_fl_long_doors_1": {"zones": [], "anchors": ["fl_long_doors"]},
    "util_fl_long_doors_2": {"zones": [], "anchors": ["fl_long_doors"]},
    "util_fl_mid_doors_1": {"zones": [], "anchors": ["fl_mid_doors"]},
    "util_fl_lower_tun_1": {"zones": [], "anchors": ["fl_lower_tun"]},
    "util_quiet": {"zones": ["B_TUN_UP", "MID_UP", "LONG_UP"], "anchors": []},
    "pos_btun_2": {"zones": ["B_TUN_UP"], "anchors": []},
    "pos_btun_3": {"zones": ["B_TUN_UP"], "anchors": []},
    "pos_lower_1": {"zones": ["LOWER_UP"], "anchors": []},
    "pos_mid_2": {"zones": ["MID_UP"], "anchors": []},
    "pos_short_2": {"zones": ["SHORT_UP"], "anchors": []},
    "pos_long_2": {"zones": ["LONG_UP"], "anchors": []},
    "pos_long_3": {"zones": ["LONG_UP"], "anchors": []},
    "pos_dual_a": {"zones": ["LONG_UP", "SHORT_UP"], "anchors": []},
    "pos_dual_b": {"zones": ["MID_UP", "LOWER_UP", "B_TUN_UP"], "anchors": []},
    "combo_longcor_btun2": {"zones": ["B_TUN_UP"], "anchors": ["sm_long_corner"]},
    "combo_mid_btun2": {"zones": ["MID_UP", "LOWER_UP", "B_TUN_UP"], "anchors": []},
    "combo_xbox_short": {"zones": ["SHORT_UP"], "anchors": ["sm_xbox"]},
    "combo_mid_lower": {"zones": ["LOWER_UP"], "anchors": ["sm_mid_doors"]},
    "combo_fl_long_2": {"zones": ["LONG_UP"], "anchors": ["fl_long_doors"]},
}


def clear_caches() -> None:
    get_summary.cache_clear()
    get_packages.cache_clear()
    get_tells.cache_clear()
    get_tell_visual.cache_clear()
    _load_match_tables.cache_clear()


@lru_cache(maxsize=1)
def get_summary() -> dict[str, Any]:
    path = INDEX_DIR / "summary.json"
    if not path.is_file():
        raise FileNotFoundError("dust2_index/summary.json not built yet")
    return json.loads(path.read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def get_packages() -> dict[str, Any]:
    path = INDEX_DIR / "packages.json"
    if not path.is_file():
        raise FileNotFoundError("dust2_index/packages.json not built yet")
    return json.loads(path.read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def get_tells() -> dict[str, Any]:
    path = INDEX_DIR / "tells.json"
    if not path.is_file():
        raise FileNotFoundError("dust2_index/tells.json not built yet")
    return json.loads(path.read_text(encoding="utf-8"))


def query_packages(team: str = "__ALL__", family: str = "all", site: str = "all") -> dict[str, Any]:
    raw = get_packages()
    if team == "__ALL__":
        items = raw.get("__ALL__", [])
    else:
        items = raw.get("teams", {}).get(team, [])
    if family != "all":
        items = [x for x in items if x["family"] == family]
    if site != "all":
        items = [x for x in items if x["site"] == site]
    return {
        "team": team,
        "available_teams": sorted(raw.get("teams", {}).keys()),
        "total": len(items),
        "items": items,
    }


def query_tells(target: str = "SITE_A", team: str = "__ALL__") -> dict[str, Any]:
    raw = get_tells()
    teams_map = raw.get("teams", {})
    if team == "__ALL__":
        bucket = raw
    else:
        if team not in teams_map:
            raise KeyError(f"Unknown or insufficient-sample team: {team}")
        bucket = teams_map[team]
    targets = bucket.get("targets", {})
    if target not in targets:
        # Fallback cleanly to first available target when switching to a smaller team
        if targets:
            target = next(iter(targets.keys()))
        else:
            raise KeyError(f"No tell targets for team={team}")
    return {
        "team": team,
        "available_teams": [
            {"team": k, "n_matches": v.get("n_matches", 0), "n_exec_positives": v.get("n_exec_positives", 0)}
            for k, v in sorted(teams_map.items(), key=lambda kv: (-kv[1].get("n_matches", 0), kv[0]))
        ],
        "n_samples": bucket.get("n_samples", 0),
        "n_exec_positives": bucket.get("n_exec_positives", 0),
        "n_matches": bucket.get("n_matches", 0),
        "lead_gap_seconds": raw.get("lead_gap_seconds", 8.0),
        "lookback_seconds": raw.get("lookback_seconds", 28.0),
        "overall_fate_rates": bucket.get("overall_fate_rates", {}),
        "ab_baseline": bucket.get("ab_baseline", {"a_rate": 0.5, "b_rate": 0.5, "n_exec": 0}),
        "audit_policy": raw.get("audit_policy", {}),
        "available_targets": [
            {"id": k, "label_zh": v["label_zh"], "label_en": v["label_en"], "n_positives": v["n_positives"]}
            for k, v in targets.items()
        ],
        "selected": targets[target],
    }


def _sample_window_visual(examples: list[dict[str, Any]], focus_anchors: set[str], focus_zones: set[str]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Extract real [t-28s, t-8s) T-player dots and opener utility arcs from up to 8 example rounds."""
    pts: list[dict[str, Any]] = []
    arcs: list[dict[str, Any]] = []
    for ex in examples[:8]:
        try:
            tables = _load_match_tables(ex["match_key"])
        except KeyError:
            continue
        t_anchor = float(ex["t_anchor"])
        t0 = max(0.0, t_anchor - LOOKBACK_END_SECONDS)
        t1 = max(0.0, t_anchor - LEAD_GAP_SECONDS)
        rd = int(ex["round"])
        pos_df: pd.DataFrame = tables["positions"]
        gren_df: pd.DataFrame = tables["grenades"]

        pos_r = pos_df[
            (pos_df["round"] == rd)
            & (pos_df["side"] == "T")
            & (pos_df["health"] > 0)
            & (pos_df["seconds"] >= t0)
            & (pos_df["seconds"] < t1)
        ]
        if not pos_r.empty:
            # One representative dot per alive T player (prioritize focused staging zone if visited)
            for pname, grp in pos_r.groupby("player", observed=True):
                grp_sorted = grp.sort_values("seconds")
                chosen = grp_sorted.iloc[len(grp_sorted) // 2]
                if focus_zones:
                    in_zone = grp_sorted[grp_sorted["area"].astype(str).map(UPSTREAM_AREA_TO_ZONE).isin(focus_zones)]
                    if not in_zone.empty:
                        chosen = in_zone.iloc[len(in_zone) // 2]
                if pd.isna(chosen.x) or pd.isna(chosen.y):
                    continue
                rx, ry = world_to_radar(float(chosen.x), float(chosen.y))
                area_str = str(chosen.area)
                zone_key = UPSTREAM_AREA_TO_ZONE.get(area_str, "")
                pts.append({
                    "x": rx,
                    "y": ry,
                    "player": str(pname),
                    "zone": zone_key,
                    "in_focus": zone_key in focus_zones if focus_zones else False,
                    "round": rd,
                })

        gren_r = gren_df[
            (gren_df["round"] == rd)
            & (gren_df["side"] == "T")
            & (gren_df["seconds"] >= t0)
            & (gren_df["seconds"] < t1)
        ].dropna(subset=["x", "y"])
        for g_row in gren_r.itertuples(index=False):
            gt = str(g_row.grenade_type).lower()
            gx, gy = float(g_row.x), float(g_row.y)
            if focus_anchors:
                # Match anchor distance loosely for visual display
                matched_id = ""
                for aid in focus_anchors:
                    a = ALL_ANCHORS.get(aid)
                    if a and a.grenade_type == gt and math.hypot(gx - a.x, gy - a.y) <= a.radius:
                        matched_id = aid
                        break
                if not matched_id:
                    continue
            else:
                # For positioning tells, only show smoke/molotov/flash opener arcs inside [t-28, t-8)
                if gt not in ("smoke", "molotov", "flash"):
                    continue
                matched_id = ""
            fx = float(g_row.throw_x) if pd.notna(g_row.throw_x) else gx
            fy = float(g_row.throw_y) if pd.notna(g_row.throw_y) else gy
            rx, ry = world_to_radar(gx, gy)
            rfx, rfy = world_to_radar(fx, fy)
            arcs.append({
                "type": gt,
                "fromX": rfx,
                "fromY": rfy,
                "x": rx,
                "y": ry,
                "anchor_id": matched_id,
                "round": rd,
            })
    return pts, arcs[:36]


@lru_cache(maxsize=64)
def get_tell_visual(target: str, feature: str, team: str = "__ALL__") -> dict[str, Any]:
    tells_resp = query_tells(target=target, team=team)
    row = next((r for r in tells_resp["selected"]["tells"] if r["feature"] == feature), None)
    if row is None:
        raise KeyError(f"Tell feature not found: {feature}")

    spec = _TELL_VISUAL_SPEC.get(feature, {"zones": [], "anchors": []})
    focus_zones = set(spec["zones"])
    focus_anchors = set(spec["anchors"])
    target_site = "A" if target.startswith("SITE_A") or target.startswith("A_") else "B"

    tp_pts, tp_arcs = _sample_window_visual(row["hit_examples"], focus_anchors, focus_zones)
    fp_pts, fp_arcs = _sample_window_visual(row["fp_examples"], focus_anchors, focus_zones)

    anchors_out = []
    for aid in spec["anchors"]:
        a = ALL_ANCHORS.get(aid)
        if not a:
            continue
        rx, ry = world_to_radar(a.x, a.y)
        anchors_out.append({
            "id": a.id,
            "type": a.grenade_type,
            "label_zh": a.label_zh,
            "label_en": a.label_en,
            "x": rx,
            "y": ry,
        })

    zones_out = [{"id": zid, **_STAGING_ZONES[zid]} for zid in spec["zones"] if zid in _STAGING_ZONES]
    return {
        "target": target,
        "target_site": target_site,
        "feature": feature,
        "zones": zones_out,
        "anchors": anchors_out,
        "tp_points": tp_pts,
        "tp_arcs": tp_arcs,
        "fp_points": fp_pts,
        "fp_arcs": fp_arcs,
    }


@lru_cache(maxsize=24)
def _load_match_tables(match_key: str) -> dict[str, pd.DataFrame | dict[str, Any]]:
    mdir = COMPACT_DIR / match_key
    if not (mdir / "meta.json").is_file():
        raise KeyError(f"Match not found: {match_key}")
    meta = json.loads((mdir / "meta.json").read_text(encoding="utf-8"))
    out: dict[str, Any] = {"meta": meta}
    for name in ("rounds", "positions", "grenades", "kills", "bomb_events", "economy"):
        p = mdir / f"{name}.parquet"
        out[name] = pd.read_parquet(p) if p.is_file() else pd.DataFrame()
    return out


def _normalize_gren_token(item: str) -> str | None:
    s = item.lower()
    if "smoke" in s:
        return "smoke"
    if "flash" in s:
        return "flash"
    if "explosive" in s or "he grenade" in s:
        return "he"
    if "molotov" in s or "incendiary" in s:
        return "molotov"
    if "decoy" in s:
        return "decoy"
    return None


def _pick_primary_weapon(inv: list[str]) -> str:
    skip_words = ("knife", "bayonet", "karambit", "daggers", "grenade", "flashbang", "molotov", "incendiary", "decoy", "c4", "zeus")
    pistols = ("glock", "usp", "p2000", "p250", "five-seven", "tec-9", "cz75", "desert eagle", "r8", "dual berettas")
    primary_list = []
    pistol_list = []
    for raw in inv:
        low = str(raw).lower()
        if any(w in low for w in skip_words):
            continue
        if any(w in low for w in pistols):
            pistol_list.append(str(raw))
        else:
            primary_list.append(str(raw))
    if primary_list:
        return primary_list[0]
    if pistol_list:
        return pistol_list[0]
    return ""


def get_round_replay(match_key: str, round_num: int, lang: str = "zh") -> dict[str, Any]:
    tables = _load_match_tables(match_key)
    rounds_df: pd.DataFrame = tables["rounds"]
    pos_df: pd.DataFrame = tables["positions"]
    gren_df: pd.DataFrame = tables["grenades"]
    kills_df: pd.DataFrame = tables["kills"]
    bomb_df: pd.DataFrame = tables["bomb_events"]
    econ_df: pd.DataFrame = tables["economy"]
    meta: dict[str, Any] = tables["meta"]

    r_match = rounds_df[rounds_df["round"] == round_num]
    if r_match.empty:
        raise KeyError(f"Round {round_num} not found in {match_key}")
    r_row = r_match.iloc[0]

    pos_r = pos_df[pos_df["round"] == round_num].sort_values("seconds")
    gren_r = gren_df[gren_df["round"] == round_num].dropna(subset=["x", "y", "seconds"])
    kills_r = kills_df[kills_df["round"] == round_num] if not kills_df.empty else pd.DataFrame()
    bomb_r = bomb_df[bomb_df["round"] == round_num] if not bomb_df.empty else pd.DataFrame()

    max_s = float(pos_r["seconds"].max()) if not pos_r.empty else 60.0
    if not gren_r.empty:
        g_max = pd.to_numeric(gren_r.get("land_seconds"), errors="coerce").max()
        if pd.notna(g_max):
            max_s = max(max_s, float(g_max))
    maximum = round(max(10.0, max_s), 2)

    bomb_plant_raw = r_row.get("bomb_plant_seconds")
    bomb_plant = _safe_float(bomb_plant_raw)

    players = []
    if not pos_r.empty:
        for (name, team, side), grp in pos_r.groupby(["player", "team", "side"], observed=True):
            path = []
            for row in grp[["seconds", "x", "y", "health"]].itertuples(index=False):
                if pd.isna(row.x) or pd.isna(row.y):
                    continue
                rx, ry = world_to_radar(float(row.x), float(row.y))
                path.append([round(float(row.seconds), 2), rx, ry, int(row.health)])
            if path:
                players.append({
                    "name": str(name),
                    "team": str(team),
                    "side": str(side).upper(),
                    "path": path,
                })

    utilities = []
    for row in gren_r.itertuples(index=False):
        gt = str(row.grenade_type).lower()
        t0 = float(row.seconds)
        land = float(row.land_seconds) if pd.notna(row.land_seconds) else t0
        end = _safe_float(row.effect_end_seconds) if hasattr(row, "effect_end_seconds") else None
        rx, ry = world_to_radar(float(row.x), float(row.y))
        fx = float(row.throw_x) if pd.notna(row.throw_x) else float(row.x)
        fy = float(row.throw_y) if pd.notna(row.throw_y) else float(row.y)
        rfx, rfy = world_to_radar(fx, fy)
        traj_pts = []
        raw_traj = getattr(row, "trajectory", "[]")
        if isinstance(raw_traj, str) and raw_traj.startswith("["):
            try:
                for pt in json.loads(raw_traj):
                    if len(pt) >= 3:
                        px, py = world_to_radar(float(pt[1]), float(pt[2]))
                        traj_pts.append([round(float(pt[0]), 2), px, py])
            except Exception:
                traj_pts = []
        utilities.append({
            "t": round(t0, 2),
            "land": round(land, 2),
            "end": end,
            "fromX": rfx,
            "fromY": rfy,
            "x": rx,
            "y": ry,
            "path": traj_pts,
            "type": gt,
            "label": _GREN_LABEL_ZH.get(gt, gt.upper()) if lang == "zh" else gt.upper(),
            "thrower": str(row.thrower),
        })

    kills = []
    for row in kills_r.itertuples(index=False):
        if pd.isna(row.x) or pd.isna(row.y):
            continue
        rx, ry = world_to_radar(float(row.x), float(row.y))
        w_raw = str(row.weapon)
        kills.append({
            "t": round(float(row.seconds), 2),
            "x": rx,
            "y": ry,
            "attacker": str(row.attacker),
            "attacker_side": str(row.attacker_side).upper(),
            "victim": str(row.victim),
            "weapon": w_raw,
            "weapon_zh": weapon_display_name(w_raw, english=False),
            "weapon_en": weapon_display_name(w_raw, english=True),
            "first": bool(getattr(row, "is_first_kill", False)),
        })

    bomb_events = []
    for row in bomb_r.itertuples(index=False):
        bx = getattr(row, "x", None)
        site = str(getattr(row, "bombsite", "") or "")
        if site not in ("A", "B") and bx is not None and pd.notna(bx):
            site = "A" if float(bx) > 0 else "B"
        bomb_events.append({
            "t": round(float(row.seconds), 2),
            "event": str(row.event),
            "player": str(getattr(row, "player", "")),
            "team": str(getattr(row, "team", "")),
            "site": site,
        })

    # Simple 1s alive curves for timeline strip
    t_curve, ct_curve = [], []
    if not pos_r.empty:
        pos_sec = pos_r.copy()
        pos_sec["sec_bin"] = pos_sec["seconds"].round(0).astype(int)
        for sec, grp in pos_sec.groupby("sec_bin"):
            latest = grp.sort_values("seconds").drop_duplicates("player", keep="last")
            alive = latest[latest["health"] > 0]
            t_curve.append([int(sec), int((alive["side"] == "T").sum())])
            ct_curve.append([int(sec), int((alive["side"] == "CT").sum())])

    markers = [
        {
            "t": k["t"],
            "kind": "kill",
            "actor": k["attacker"],
            "victim": k["victim"],
            "actor_side": k["attacker_side"],
            "site": "",
        }
        for k in kills
    ]
    for b in bomb_events:
        if b["event"] in ("plant", "defuse", "detonate"):
            markers.append({
                "t": b["t"],
                "kind": b["event"],
                "actor": b["player"],
                "victim": "",
                "actor_side": "T" if b["event"] == "plant" else "CT",
                "site": b["site"],
            })
    markers.sort(key=lambda m: m["t"])

    # Real per-player roster from economy.parquet (HP comes live from positions.path!)
    econ_r = econ_df[econ_df["round"] == round_num] if not econ_df.empty else pd.DataFrame()
    econ_by_player: dict[str, dict[str, Any]] = {}
    if not econ_r.empty:
        for e_row in econ_r.itertuples(index=False):
            pname = str(e_row.player)
            raw_inv = getattr(e_row, "inventory", "[]")
            inv_list: list[str] = []
            if isinstance(raw_inv, str) and raw_inv.startswith("["):
                try:
                    inv_list = [str(x) for x in json.loads(raw_inv)]
                except Exception:
                    inv_list = []
            grens = [g for x in inv_list if (g := _normalize_gren_token(x)) is not None]
            econ_by_player[pname] = {
                "armor": int(e_row.armor) if pd.notna(getattr(e_row, "armor", None)) else 0,
                "has_helmet": bool(getattr(e_row, "has_helmet", False)),
                "has_defuser": bool(getattr(e_row, "has_defuser", False)),
                "equip_value": int(e_row.current_equip_value) if pd.notna(getattr(e_row, "current_equip_value", None)) else 0,
                "cash_after_buy": int(e_row.cash_after_buy) if pd.notna(getattr(e_row, "cash_after_buy", None)) else 0,
                "primary_weapon": _pick_primary_weapon(inv_list),
                "start_grenades": grens,
            }

    roster = []
    for p in players:
        pname = p["name"]
        ec = econ_by_player.get(pname, {})
        death_ts = [k["t"] for k in kills if k["victim"] == pname]
        roster.append({
            "name": pname,
            "team": p["team"],
            "side": p["side"],
            "armor": ec.get("armor", 0),
            "has_helmet": ec.get("has_helmet", False),
            "has_defuser": ec.get("has_defuser", False),
            "equip_value": ec.get("equip_value", 0),
            "cash_after_buy": ec.get("cash_after_buy", 0),
            "primary_weapon": ec.get("primary_weapon", ""),
            "start_grenades": ec.get("start_grenades", []),
            "death_t": min(death_ts) if death_ts else None,
        })
    roster.sort(key=lambda r: (0 if r["side"] == "T" else 1, r["name"].lower()))

    return {
        "match_key": match_key,
        "event": meta.get("event", ""),
        "team_a": meta.get("team_a", ""),
        "team_b": meta.get("team_b", ""),
        "map": MAP_NAME,
        "round": round_num,
        "winner": str(r_row.get("winner", "")),
        "winning_side": str(r_row.get("winning_side", "")),
        "maximum": maximum,
        "roundClock": 115.0,
        "bombPlant": bomb_plant,
        "bombClock": 40.0,
        "players": players,
        "roster": roster,
        "utilities": utilities,
        "kills": kills,
        "bombEvents": bomb_events,
        "loadoutTimeline": {"available": False, "round": round_num, "events": []},
        "hudRules": hud_weapon_rules_payload(),
        "curves": {"t": t_curve, "ct": ct_curve, "markers": markers},
        "economy": [],
        "navmesh_zh": NAVMESH_ZH,
    }
