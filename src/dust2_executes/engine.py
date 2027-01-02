"""Core engine for de_dust2 execute archetypes, sub-variants, and anti-leakage early tells."""

from __future__ import annotations

import json
import math
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from src.map_geometry import load_map_metadata

from .catalog import (
    ALL_ANCHORS,
    AREA_TO_ZONE,
    EXCLUDED_EXECUTE_ANCHORS,
    FAMILY_META,
    FLASH_ANCHORS,
    MOLOTOV_ANCHORS,
    NAVMESH_ZH,
    SMOKE_ANCHORS,
    UPSTREAM_AREA_TO_ZONE,
    UPSTREAM_TELL_ANCHORS,
    UtilityAnchor,
    assign_subvariant,
)

MAP_NAME = "de_dust2"
_MAP_META = load_map_metadata(MAP_NAME)
_POS_X = float(_MAP_META["pos_x"])
_POS_Y = float(_MAP_META["pos_y"])
_SCALE = float(_MAP_META["scale"])

EXEC_FAMILIES = ("A_SPLIT", "A_SHORT", "A_LONG", "B_SPLIT", "B_TUNNEL")
CTRL_FAMILIES = ("A_LONG_CTRL", "MID_DEFAULT")
ALL_FAMILIES = EXEC_FAMILIES + CTRL_FAMILIES

WINDOW_SECONDS = 6.5
MAX_SPAN_SECONDS = 10.5

# Strict anti-leakage pre-execute observation window: [t_exec - 28s, t_exec - 8s).
# Hard 8-second lead gap guarantees mid-air flashes/smokes and site-entry movement never leak in.
LEAD_GAP_SECONDS = 8.0
LOOKBACK_END_SECONDS = 28.0
CONTROL_CLOCKS = (32.0, 48.0, 66.0, 84.0, 100.0)


def world_to_radar(x: float, y: float) -> tuple[float, float]:
    return (round((float(x) - _POS_X) / _SCALE, 2), round((_POS_Y - float(y)) / _SCALE, 2))


def match_anchor(grenade_type: str, x: float, y: float) -> UtilityAnchor | None:
    if not (math.isfinite(x) and math.isfinite(y)):
        return None
    if grenade_type == "smoke":
        pool = SMOKE_ANCHORS
    elif grenade_type == "molotov":
        pool = MOLOTOV_ANCHORS
    elif grenade_type == "flash":
        pool = FLASH_ANCHORS
    else:
        return None
    best: UtilityAnchor | None = None
    best_d = float("inf")
    for a in pool:
        d = math.hypot(x - a.x, y - a.y)
        if d <= a.radius and d < best_d:
            best = a
            best_d = d
    return best


def classify_economy_tier(equip_values: list[float]) -> str:
    if not equip_values:
        return "unknown"
    avg = sum(equip_values) / len(equip_values)
    if avg <= 1200:
        return "pistol_or_eco"
    if avg <= 2200:
        return "eco"
    if avg <= 3400:
        return "half_force"
    return "full_buy"


def _round_economy_by_team(econ_df: pd.DataFrame) -> dict[tuple[int, str], tuple[str, float]]:
    if econ_df is None or econ_df.empty:
        return {}
    out: dict[tuple[int, str], tuple[str, float]] = {}
    for (rd, side), grp in econ_df.groupby(["round", "side"], observed=True):
        vals = (
            pd.to_numeric(grp.get("current_equip_value", pd.Series(dtype=float)), errors="coerce")
            .dropna()
            .tolist()
        )
        out[(int(rd), str(side).upper())] = (
            classify_economy_tier(vals),
            round(float(np.mean(vals)), 0) if vals else 0.0,
        )
    return out


def _zone_counts_in_window(
    pos_r: pd.DataFrame,
    t0: float,
    t1: float,
    side: str = "T",
    area_map: dict[str, str] | None = None,
) -> dict[str, int]:
    """Count distinct alive players visiting each zone within [t0, t1]."""
    mapping = area_map if area_map is not None else AREA_TO_ZONE
    sub = pos_r[
        (pos_r["side"] == side)
        & (pos_r["health"] > 0)
        & (pos_r["seconds"] >= t0)
        & (pos_r["seconds"] <= t1)
    ]
    if sub.empty:
        return {}
    zones_by_player: dict[str, set[str]] = defaultdict(set)
    for row in sub[["player", "area"]].itertuples(index=False):
        z = mapping.get(str(row.area))
        if z:
            zones_by_player[str(row.player)].add(z)
    counts: Counter[str] = Counter()
    for zs in zones_by_player.values():
        for z in zs:
            counts[z] += 1
    return dict(counts)


def _alive_counts_at(pos_r: pd.DataFrame, t: float) -> tuple[int, int]:
    sub = pos_r[(pos_r["seconds"] >= t - 1.0) & (pos_r["seconds"] <= t + 0.5)]
    if sub.empty:
        return (5, 5)
    latest = sub.sort_values("seconds").drop_duplicates("player", keep="last")
    alive = latest[latest["health"] > 0]
    return int((alive["side"] == "T").sum()), int((alive["side"] == "CT").sum())


def _build_signature(core_util: list[dict[str, Any]]) -> tuple[str, str, str, list[str]]:
    """Build deterministic signature from sorted unique smoke + molotov anchor IDs."""
    sm_ids = sorted({u["node_id"] for u in core_util if u["type"] == "smoke" and u["node_id"]})
    mol_ids = sorted({u["node_id"] for u in core_util if u["type"] == "molotov" and u["node_id"]})
    ids = sm_ids + mol_ids
    if not ids:
        return "unanchored", "未归类道具", "Unanchored", []
    sig_id = "+".join(ids)
    sm_zh = [ALL_ANCHORS[i].label_zh.removesuffix("烟") for i in sm_ids]
    mol_zh = [ALL_ANCHORS[i].label_zh.removesuffix("火") for i in mol_ids]
    sm_en = [ALL_ANCHORS[i].label_en for i in sm_ids]
    mol_en = [ALL_ANCHORS[i].label_en for i in mol_ids]
    parts_zh = []
    if sm_zh:
        parts_zh.append("烟:" + "+".join(sm_zh))
    if mol_zh:
        parts_zh.append("火:" + "+".join(mol_zh))
    parts_en = []
    if sm_en:
        parts_en.append("S:" + "+".join(sm_en))
    if mol_en:
        parts_en.append("M:" + "+".join(mol_en))
    return sig_id, " · ".join(parts_zh), " · ".join(parts_en), ids


def _classify_burst(
    core_util: list[dict[str, Any]],
    pos_r: pd.DataFrame,
    t_start: float,
    t_end: float,
    bomb_site: str | None,
    bomb_plant_s: float | None,
) -> tuple[str, bool]:
    regions = Counter(u["region"] for u in core_util if u["region"])
    ids = {u["node_id"] for u in core_util if u["node_id"]}
    zc = _zone_counts_in_window(pos_r, t_start - 3.0, t_end + 12.0, side="T")
    long_p = zc.get("LONG", 0)
    short_p = zc.get("SHORT", 0)
    mid_p = zc.get("MID", 0)
    btun_p = zc.get("B_TUN", 0)
    a_site_p = zc.get("A_SITE", 0)
    b_site_p = zc.get("B_SITE", 0)

    a_score = regions.get("A_EXEC", 0) * 2
    b_score = regions.get("B_EXEC", 0) * 2
    mid_score = regions.get("MID_CTRL", 0) + regions.get("LONG_CTRL", 0)

    planted_soon_site: str | None = None
    if bomb_site in ("A", "B") and bomb_plant_s is not None and (t_start - 1.0 <= bomb_plant_s <= t_end + 26.0):
        planted_soon_site = bomb_site
        if bomb_site == "A":
            a_score += 2
        else:
            b_score += 2

    if a_score == 0 and b_score == 0:
        return "MID_DEFAULT", False

    # sm_ct_left is uniquely thrown from Mid/Xbox to smoke CT ramp for Mid-to-B splits.
    # Evaluate before cross-map default filtering so sm_ct_left + sm_ct_spawn stays B_SPLIT.
    if "sm_ct_left" in ids and planted_soon_site != "A" and b_score >= 2:
        committed = (planted_soon_site == "B") or (b_site_p >= 2)
        if not committed and b_score < 4 and mid_score >= 1 and "sm_ct_spawn" not in ids:
            return "MID_DEFAULT", False
        return "B_SPLIT", committed

    # Cross-map simultaneous defaults (e.g. 1 B Tunnel smoke + 1 A Short molly, opposite sides, no commit)
    a_nodes = [u for u in core_util if u["region"] == "A_EXEC"]
    b_nodes = [u for u in core_util if u["region"] == "B_EXEC"]
    if a_nodes and b_nodes and len(core_util) <= 3 and planted_soon_site is None:
        return "MID_DEFAULT", False

    has_b_anchor = bool(
        ids & {"sm_b_doors", "sm_ct_left", "sm_b_tunnel", "mol_b_doors_out", "mol_b_site", "mol_b_backplat", "mol_b_car"}
    )
    if b_score > a_score or (b_score == a_score and has_b_anchor and b_site_p >= a_site_p):
        has_b_doors = "sm_b_doors" in ids or "sm_ct_left" in ids or "mol_b_doors_out" in ids
        has_b_tun = "sm_b_tunnel" in ids or "mol_b_backplat" in ids or "mol_b_car" in ids
        committed = (planted_soon_site == "B") or (b_site_p >= 2)
        if not committed and b_score < 4 and mid_score >= 1:
            return "MID_DEFAULT", False
        if (has_b_doors and (mid_p >= 1 or zc.get("LOWER", 0) >= 1)) or ("sm_ct_left" in ids):
            return "B_SPLIT", committed
        if has_b_tun or btun_p >= 2:
            return "B_TUNNEL", committed
        return "B_SPLIT" if mid_p >= btun_p else "B_TUNNEL", committed

    # A-side burst classification
    a_commit_sub = pos_r[
        (pos_r["side"] == "T")
        & (pos_r["health"] > 0)
        & (pos_r["seconds"] >= t_start - 1.0)
        & (pos_r["seconds"] <= t_end + 15.0)
        & (pos_r["area"].isin(["BombsiteA", "ARamp", "ExtendedA", "UnderA"]))
    ]["player"].nunique()
    committed = (planted_soon_site == "A") or (a_commit_sub >= 2)

    has_long_util = "sm_long_cross" in ids or "mol_car" in ids or "mol_a_ramp" in ids
    has_short_util = (
        "sm_short_site" in ids
        or "sm_ct_elevator" in ids
        or "sm_short_close" in ids
        or "mol_short_corner" in ids
    )
    # Separate A Long takes (Long Cross + Car molly without pushing onto site/ramp) from site executes.
    if not committed and has_long_util and not has_short_util and ("mol_a_site" not in ids) and ("mol_goose" not in ids):
        return "A_LONG_CTRL", False
    if not committed and ("sm_long_cross" in ids) and ("mol_car" in ids):
        return "A_LONG_CTRL", False

    if not committed and a_score <= 2 and (mid_score >= 1 or regions.get("A_EXEC", 0) <= 1):
        if "sm_ct_spawn" in ids and len(core_util) <= 2:
            return "MID_DEFAULT", False
        if len(core_util) < 2:
            return "MID_DEFAULT", False
    if (long_p >= 1 and short_p >= 1) or (has_long_util and has_short_util):
        return "A_SPLIT", committed
    if has_long_util or (long_p >= short_p + 1 and zc.get("LONG", 0) >= 1):
        return "A_LONG", committed
    return "A_SHORT", committed


# (label_zh, label_en, category)
# category: "utility" (CT-observable opener utility) | "positioning" (demo-review upstream staging)
#           | "combo" (utility + upstream staging) | "context" (clock / econ / manpower)
TELL_META: dict[str, tuple[str, str, str]] = {
    "util_sm_long_corner": ("前8–28s 匪家A大拐角烟", "Long Corner smoke (t-28..-8s)", "utility"),
    "util_sm_xbox": ("前8–28s X箱烟", "Xbox smoke (t-28..-8s)", "utility"),
    "util_sm_mid_doors": ("前8–28s 中门烟", "Mid Doors smoke (t-28..-8s)", "utility"),
    "util_mol_catwalk": ("前8–28s X箱/A小火", "Catwalk/Xbox molly (t-28..-8s)", "utility"),
    "util_mol_short_stairs": ("前8–28s A小楼梯火", "Short Stairs molly (t-28..-8s)", "utility"),
    "util_mol_lower_tun": ("前8–28s B1火", "Lower Tunnel molly (t-28..-8s)", "utility"),
    "util_fl_long_doors_1": ("前8–28s 抢A大闪", "Long Doors flash (t-28..-8s)", "utility"),
    "util_fl_long_doors_2": ("前8–28s 抢A大闪 ≥ 2 颗", "≥2 Long Doors flashes (t-28..-8s)", "utility"),
    "util_fl_mid_doors_1": ("前8–28s 中门闪", "Mid Doors flash (t-28..-8s)", "utility"),
    "util_fl_lower_tun_1": ("前8–28s B1闪", "Lower Tunnel flash (t-28..-8s)", "utility"),
    "util_quiet": ("前8–28s 无前置道具（静默）", "Quiet: no opener utility", "utility"),
    "pos_btun_2": ("B二/洞外前置集结 ≥ 2 人", "≥2 T staging Upper Tunnel", "positioning"),
    "pos_btun_3": ("B二/洞外前置集结 ≥ 3 人", "≥3 T staging Upper Tunnel", "positioning"),
    "pos_lower_1": ("B1下洞出现T控图", "T presence in Lower Tunnel", "positioning"),
    "pos_mid_2": ("中路/匪口前置集结 ≥ 2 人", "≥2 T staging Mid", "positioning"),
    "pos_short_2": ("A小平台/楼梯前置 ≥ 2 人", "≥2 T staging Cat/Stairs", "positioning"),
    "pos_long_2": ("A大/A门前置 ≥ 2 人", "≥2 T staging Long/Doors", "positioning"),
    "pos_long_3": ("A大/A门前置 ≥ 3 人", "≥3 T staging Long/Doors", "positioning"),
    "pos_dual_a": ("A大 + A小双线前置控图", "Dual Long + Short staging", "positioning"),
    "pos_dual_b": ("中路/B1 + B二双线前置", "Dual Mid/Lower + Upper Tunnel", "positioning"),
    "combo_longcor_btun2": ("A大拐角烟 + B二 ≥ 2 人（疑似佯攻）", "Long Corner smoke + ≥2 Upper Tunnel", "combo"),
    "combo_mid_btun2": ("中路/B1有人 + B二 ≥ 2 人", "Mid/Lower presence + ≥2 Upper Tunnel", "combo"),
    "combo_xbox_short": ("X箱烟 + A小楼梯/平台有人", "Xbox smoke + Short staging", "combo"),
    "combo_mid_lower": ("中门烟 + B1有人", "Mid Doors smoke + Lower Tunnel", "combo"),
    "combo_fl_long_2": ("抢A大闪 + A大 ≥ 2 人", "Long flash + ≥2 Long staging", "combo"),
    "ctx_full_buy": ("全起局（均值>$3400）", "Full buy (avg >$3400)", "context"),
    "ctx_half_force": ("半起 / 强起 / Eco", "Half / Force / Eco", "context"),
    "ctx_clock_early": ("开局提速段 (<38s)", "Early clock (<38s)", "context"),
    "ctx_clock_mid": ("默认转进攻段 (38–75s)", "Mid-round clock (38–75s)", "context"),
    "ctx_clock_late": ("残局末段 (≥75s)", "Late clock (≥75s)", "context"),
    "ctx_man_adv": ("人数优势 (T > CT)", "Man advantage (T > CT)", "context"),
}

TELL_LABELS: dict[str, tuple[str, str]] = {k: (v[0], v[1]) for k, v in TELL_META.items()}


def extract_pre_features(
    gren_r: pd.DataFrame,
    pos_r: pd.DataFrame,
    t_anchor: float,
    econ_tier: str,
) -> dict[str, bool]:
    """Extract strictly anti-leakage early-tell features inside [t_anchor - 28s, t_anchor - 8s)."""
    t0 = max(0.0, t_anchor - LOOKBACK_END_SECONDS)
    t1 = max(0.0, t_anchor - LEAD_GAP_SECONDS)
    pre_g = gren_r[(gren_r["side"] == "T") & (gren_r["seconds"] >= t0) & (gren_r["seconds"] < t1)]
    cnt: Counter[str] = Counter()
    for row in pre_g.itertuples(index=False):
        a = match_anchor(str(row.grenade_type), float(row.x), float(row.y))
        if a is not None and a.id in UPSTREAM_TELL_ANCHORS:
            cnt[a.id] += 1

    zc = _zone_counts_in_window(pos_r, t0, t1, side="T", area_map=UPSTREAM_AREA_TO_ZONE)
    t_alive, ct_alive = _alive_counts_at(pos_r, t1)

    return {
        "util_sm_long_corner": cnt["sm_long_corner"] > 0,
        "util_sm_xbox": cnt["sm_xbox"] > 0,
        "util_sm_mid_doors": cnt["sm_mid_doors"] > 0,
        "util_mol_catwalk": cnt["mol_catwalk"] > 0,
        "util_mol_short_stairs": cnt["mol_short_stairs"] > 0,
        "util_mol_lower_tun": cnt["mol_lower_tun"] > 0,
        "util_fl_long_doors_1": cnt["fl_long_doors"] >= 1,
        "util_fl_long_doors_2": cnt["fl_long_doors"] >= 2,
        "util_fl_mid_doors_1": cnt["fl_mid_doors"] >= 1,
        "util_fl_lower_tun_1": cnt["fl_lower_tun"] >= 1,
        "util_quiet": sum(cnt.values()) == 0,
        "pos_btun_2": zc.get("B_TUN_UP", 0) >= 2,
        "pos_btun_3": zc.get("B_TUN_UP", 0) >= 3,
        "pos_lower_1": zc.get("LOWER_UP", 0) >= 1,
        "pos_mid_2": zc.get("MID_UP", 0) >= 2,
        "pos_short_2": zc.get("SHORT_UP", 0) >= 2,
        "pos_long_2": zc.get("LONG_UP", 0) >= 2,
        "pos_long_3": zc.get("LONG_UP", 0) >= 3,
        "pos_dual_a": zc.get("LONG_UP", 0) >= 1 and zc.get("SHORT_UP", 0) >= 1,
        "pos_dual_b": (zc.get("MID_UP", 0) >= 1 or zc.get("LOWER_UP", 0) >= 1) and zc.get("B_TUN_UP", 0) >= 1,
        "combo_longcor_btun2": cnt["sm_long_corner"] > 0 and zc.get("B_TUN_UP", 0) >= 2,
        "combo_mid_btun2": (zc.get("MID_UP", 0) >= 1 or zc.get("LOWER_UP", 0) >= 1) and zc.get("B_TUN_UP", 0) >= 2,
        "combo_xbox_short": cnt["sm_xbox"] > 0 and zc.get("SHORT_UP", 0) >= 1,
        "combo_mid_lower": cnt["sm_mid_doors"] > 0 and zc.get("LOWER_UP", 0) >= 1,
        "combo_fl_long_2": cnt["fl_long_doors"] >= 1 and zc.get("LONG_UP", 0) >= 2,
        "ctx_full_buy": econ_tier == "full_buy",
        "ctx_half_force": econ_tier in ("half_force", "eco"),
        "ctx_clock_early": t_anchor < 38.0,
        "ctx_clock_mid": 38.0 <= t_anchor < 75.0,
        "ctx_clock_late": t_anchor >= 75.0,
        "ctx_man_adv": t_alive > ct_alive,
    }


def analyze_match(match_dir: Path, meta: dict[str, Any]) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    """Extract (executes, tell_samples, team_rounds) for one compact de_dust2 match."""
    rounds_df = pd.read_parquet(match_dir / "rounds.parquet")
    pos_df = pd.read_parquet(match_dir / "positions.parquet")
    gren_df = pd.read_parquet(match_dir / "grenades.parquet")
    econ_p = match_dir / "economy.parquet"
    econ_df = pd.read_parquet(econ_p) if econ_p.is_file() else pd.DataFrame()

    pos_df["side"] = pos_df["side"].astype(str)
    pos_df["team"] = pos_df["team"].astype(str)
    pos_df["player"] = pos_df["player"].astype(str)
    pos_df["area"] = pos_df["area"].astype(str)
    econ_lookup = _round_economy_by_team(econ_df)

    t_team_by_r: dict[int, str] = {}
    for rd, grp in pos_df[pos_df["side"] == "T"].groupby("round", observed=True):
        t_team_by_r[int(rd)] = str(grp["team"].mode().iat[0])

    executes: list[dict[str, Any]] = []
    tell_samples: list[dict[str, Any]] = []
    team_rounds: list[dict[str, Any]] = []

    match_key = meta["match_key"]
    event = meta["event"]
    date = meta.get("date", "")
    team_a = meta["team_a"]
    team_b = meta["team_b"]

    # Derive true plant site from bomb_events (x, y) — avoids Awpy rounds.bomb_site always returning 'B' on de_dust2.
    plant_by_r: dict[int, tuple[str, float]] = {}
    bomb_p = match_dir / "bomb_events.parquet"
    if bomb_p.is_file():
        bomb_df = pd.read_parquet(bomb_p)
        plants = bomb_df[bomb_df["event"] == "plant"].dropna(subset=["x", "seconds"])
        for p_row in plants.itertuples(index=False):
            true_site = "A" if float(p_row.x) > 0 else "B"
            plant_by_r[int(p_row.round)] = (true_site, float(p_row.seconds))

    for r_row in rounds_df.itertuples(index=False):
        rd = int(r_row.round)
        t_team = t_team_by_r.get(rd)
        if not t_team:
            continue
        opp = team_b if t_team == team_a else team_a
        t_won = str(r_row.winning_side).lower() == "t"
        plant_info = plant_by_r.get(rd)
        bomb_site = plant_info[0] if plant_info else None
        bomb_plant_s = plant_info[1] if plant_info else None
        round_end = (
            float((r_row.end - r_row.freeze_end) / 64.0)
            if pd.notna(r_row.end) and pd.notna(r_row.freeze_end)
            else 115.0
        )
        econ_tier, avg_equip = econ_lookup.get((rd, "T"), ("unknown", 0.0))

        team_rounds.append({
            "match_key": match_key,
            "event": event,
            "team": t_team,
            "opponent": opp,
            "round": rd,
            "t_won": t_won,
            "bomb_site": bomb_site,
            "econ_tier": econ_tier,
        })

        pos_r = pos_df[pos_df["round"] == rd]
        gren_r = gren_df[(gren_df["round"] == rd) & (gren_df["side"] == "T")].dropna(subset=["x", "y", "land_seconds"])
        core = gren_r[gren_r["grenade_type"].isin(["smoke", "molotov"])].sort_values("land_seconds")
        flashes = gren_r[gren_r["grenade_type"] == "flash"].sort_values("land_seconds")

        bursts: list[list[Any]] = []
        cur: list[Any] = []
        for g_row in core.itertuples(index=False):
            ls = float(g_row.land_seconds)
            if not cur:
                cur = [g_row]
                continue
            if (ls - float(cur[-1].land_seconds) <= WINDOW_SECONDS) and (ls - float(cur[0].land_seconds) <= MAX_SPAN_SECONDS):
                cur.append(g_row)
            else:
                if len(cur) >= 2:
                    bursts.append(cur)
                cur = [g_row]
        if len(cur) >= 2:
            bursts.append(cur)

        exec_times_for_round: list[float] = []
        for b_idx, burst in enumerate(bursts):
            t_start = float(burst[0].land_seconds)
            t_end = float(burst[-1].land_seconds)
            core_util = []
            for g_row in burst:
                gt = str(g_row.grenade_type)
                gx, gy = float(g_row.x), float(g_row.y)
                fx = float(g_row.throw_x) if pd.notna(g_row.throw_x) else gx
                fy = float(g_row.throw_y) if pd.notna(g_row.throw_y) else gy
                a = match_anchor(gt, gx, gy)
                rx, ry = world_to_radar(gx, gy)
                rfx, rfy = world_to_radar(fx, fy)
                core_util.append({
                    "type": gt,
                    "t": round(float(g_row.seconds), 2),
                    "land": round(float(g_row.land_seconds), 2),
                    "x": rx,
                    "y": ry,
                    "fromX": rfx,
                    "fromY": rfy,
                    "thrower": str(g_row.thrower),
                    "node_id": a.id if a else "",
                    "label_zh": a.label_zh if a else ("烟雾" if gt == "smoke" else "燃烧瓶"),
                    "label_en": a.label_en if a else gt.capitalize(),
                    "region": a.region if a else "",
                })
            if sum(1 for u in core_util if u["node_id"]) < 2:
                continue

            family, committed = _classify_burst(core_util, pos_r, t_start, t_end, bomb_site, bomb_plant_s)
            comp_fl = flashes[(flashes["land_seconds"] >= t_start - 1.5) & (flashes["land_seconds"] <= t_end + 3.5)]
            flash_items = []
            for f_row in comp_fl.itertuples(index=False):
                fx, fy = float(f_row.x), float(f_row.y)
                tfx = float(f_row.throw_x) if pd.notna(f_row.throw_x) else fx
                tfy = float(f_row.throw_y) if pd.notna(f_row.throw_y) else fy
                fa = match_anchor("flash", fx, fy)
                rx, ry = world_to_radar(fx, fy)
                rfx, rfy = world_to_radar(tfx, tfy)
                flash_items.append({
                    "type": "flash",
                    "t": round(float(f_row.seconds), 2),
                    "land": round(float(f_row.land_seconds), 2),
                    "x": rx,
                    "y": ry,
                    "fromX": rfx,
                    "fromY": rfy,
                    "thrower": str(f_row.thrower),
                    "node_id": fa.id if fa else "",
                    "label_zh": fa.label_zh if fa else "闪光",
                    "label_en": fa.label_en if fa else "Flash",
                    "region": fa.region if fa else "",
                })

            sig_id, sig_zh, sig_en, sig_ids = _build_signature(core_util)
            var_id, var_zh, var_en = assign_subvariant(family, sig_ids)
            t_alive, ct_alive = _alive_counts_at(pos_r, t_start)
            rec_id = f"{match_key}__r{rd}__b{b_idx}"
            executes.append({
                "id": rec_id,
                "match_key": match_key,
                "event": event,
                "date": date,
                "team": t_team,
                "opponent": opp,
                "round": rd,
                "t_start": round(t_start, 2),
                "t_end": round(t_end, 2),
                "replay_start": round(max(0.0, t_start - LOOKBACK_END_SECONDS), 1),
                "family": family,
                "site": FAMILY_META[family]["site"],
                "committed": committed,
                "variant_id": var_id,
                "variant_zh": var_zh,
                "variant_en": var_en,
                "sig_id": sig_id,
                "sig_zh": sig_zh,
                "sig_en": sig_en,
                "sig_nodes": sig_ids,
                "smokes": sum(1 for u in core_util if u["type"] == "smoke"),
                "molotovs": sum(1 for u in core_util if u["type"] == "molotov"),
                "flashes": len(flash_items),
                "t_won": t_won,
                "bomb_site": bomb_site,
                "bomb_plant_s": round(bomb_plant_s, 1) if bomb_plant_s is not None else None,
                "econ_tier": econ_tier,
                "avg_equip": avg_equip,
                "t_alive": t_alive,
                "ct_alive": ct_alive,
                "utilities": core_util + flash_items,
            })

            if family in EXEC_FAMILIES and committed:
                exec_times_for_round.append(t_start)
                if t_start >= LEAD_GAP_SECONDS + 5.0:
                    feats = extract_pre_features(gren_r, pos_r, t_start, econ_tier)
                    tell_samples.append({
                        "match_key": match_key,
                        "event": event,
                        "team": t_team,
                        "opponent": opp,
                        "round": rd,
                        "t_anchor": round(t_start, 2),
                        "replay_start": round(max(0.0, t_start - LOOKBACK_END_SECONDS), 1),
                        "target": family,
                        "site": FAMILY_META[family]["site"],
                        "is_exec": True,
                        "features": feats,
                    })

        # Classify round-level non-execute outcome honestly (dry hit / default stopped / save-timeout)
        round_no_exec_fate = "default_end"
        if not exec_times_for_round:
            reason_s = str(getattr(r_row, "reason", ""))
            if reason_s in ("time_ran_out", "target_saved", "t_saved"):
                round_no_exec_fate = "save_time"
            elif bomb_site == "A":
                round_no_exec_fate = "dry_hit_a"
            elif bomb_site == "B":
                round_no_exec_fate = "dry_hit_b"
            else:
                alive_t = pos_r[(pos_r["side"] == "T") & (pos_r["health"] > 0)]
                a_ent = alive_t[alive_t["area"].isin(["BombsiteA", "ARamp", "UnderA"])]["player"].nunique()
                b_ent = alive_t[alive_t["area"].isin(["BombsiteB", "BDoors", "Hole"])]["player"].nunique()
                if a_ent >= 2 and a_ent >= b_ent:
                    round_no_exec_fate = "dry_hit_a"
                elif b_ent >= 2:
                    round_no_exec_fate = "dry_hit_b"
                else:
                    round_no_exec_fate = "default_end"

        # Matched negative control samples from non-execute clock buckets
        for clk in CONTROL_CLOCKS:
            if clk >= round_end - 8.0 or clk < LEAD_GAP_SECONDS + 5.0:
                continue
            if any(abs(et - clk) <= 16.0 or (clk <= et <= clk + 22.0) for et in exec_times_for_round):
                continue
            t_alive, _ = _alive_counts_at(pos_r, clk)
            if t_alive < 3:
                continue
            if exec_times_for_round:
                fate_val = "later_exec" if any(et > clk for et in exec_times_for_round) else "default_end"
            else:
                fate_val = round_no_exec_fate
            feats = extract_pre_features(gren_r, pos_r, clk, econ_tier)
            tell_samples.append({
                "match_key": match_key,
                "event": event,
                "team": t_team,
                "opponent": opp,
                "round": rd,
                "t_anchor": round(clk, 2),
                "replay_start": round(max(0.0, clk - LOOKBACK_END_SECONDS), 1),
                "target": "NONE",
                "site": "NONE",
                "is_exec": False,
                "fate": fate_val,
                "features": feats,
            })

    # Tag positive samples with their exact fate too
    for ts in tell_samples:
        if ts.get("is_exec"):
            ts["fate"] = "a_soon" if ts["site"] == "A" else "b_soon"

    return executes, tell_samples, team_rounds


def _fmt_example(x: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": x["id"],
        "match_key": x["match_key"],
        "event": x["event"],
        "team": x["team"],
        "opponent": x["opponent"],
        "round": x["round"],
        "t_start": x["t_start"],
        "replay_start": x["replay_start"],
        "t_won": x["t_won"],
        "committed": x["committed"],
        "bomb_site": x["bomb_site"],
        "econ_tier": x["econ_tier"],
        "variant_id": x["variant_id"],
        "sig_zh": x["sig_zh"],
        "sig_en": x["sig_en"],
        "utilities": x["utilities"],
    }


def build_packages(executes: list[dict[str, Any]], team_rounds: list[dict[str, Any]]) -> dict[str, Any]:
    """Build strictly non-overlapping Execute Archetypes with collapsed sub-variants inside."""
    rounds_by_team: Counter[str] = Counter(tr["team"] for tr in team_rounds)
    matches_by_team: dict[str, set[str]] = defaultdict(set)
    for tr in team_rounds:
        matches_by_team[tr["team"]].add(tr["match_key"])

    map_execs = [e for e in executes if e["family"] in EXEC_FAMILIES]
    map_total_execs = max(1, len(map_execs))
    map_fam_counts: Counter[str] = Counter(e["family"] for e in map_execs)

    def _agg_slice(items: list[dict[str, Any]], total_t_rounds: int, match_cnt: int) -> list[dict[str, Any]]:
        groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for e in items:
            groups[e["family"]].append(e)
        total_slice_execs = max(1, len([e for e in items if e["family"] in EXEC_FAMILIES]))
        out = []

        for fam in ALL_FAMILIES:
            lst = groups.get(fam, [])
            if not lst:
                continue
            site = FAMILY_META[fam]["site"]
            n = len(lst)
            ms = len({x["match_key"] for x in lst})
            wins = sum(1 for x in lst if x["t_won"])
            plants = sum(1 for x in lst if x["bomb_site"] == site) if site in ("A", "B") else 0
            committed_n = sum(1 for x in lst if x["committed"])
            map_share = map_fam_counts.get(fam, 0) / map_total_execs if fam in EXEC_FAMILIES else 0.0
            slice_share = n / total_slice_execs if fam in EXEC_FAMILIES else 0.0
            lift = round(slice_share / map_share, 2) if map_share > 0 and fam in EXEC_FAMILIES else 1.0

            # Top canonical nodes inside this archetype (for clean overlay anchor rings)
            node_freq: Counter[str] = Counter()
            for x in lst:
                for nid in set(x["sig_nodes"]):
                    node_freq[nid] += 1
            top_nodes = [nid for nid, _ in node_freq.most_common(4)]

            # Collapsed sub-variants (each event belongs to EXACTLY ONE sub-variant)
            var_groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
            for x in lst:
                var_groups[x["variant_id"]].append(x)
            variants = []
            for vid, vlst in var_groups.items():
                vn = len(vlst)
                vms = len({x["match_key"] for x in vlst})
                vwins = sum(1 for x in vlst if x["t_won"])
                vplants = sum(1 for x in vlst if x["bomb_site"] == site) if site in ("A", "B") else 0
                vcomm = sum(1 for x in vlst if x["committed"])
                v_nodes = Counter()
                for x in vlst:
                    for nid in set(x["sig_nodes"]):
                        v_nodes[nid] += 1
                variants.append({
                    "id": vid,
                    "label_zh": vlst[0]["variant_zh"],
                    "label_en": vlst[0]["variant_en"],
                    "count": vn,
                    "committed_count": vcomm,
                    "match_count": vms,
                    "share": round(vn / n, 3),
                    "win_rate": round(vwins / vn, 3),
                    "plant_rate": round(vplants / vn, 3),
                    "median_t": round(float(np.median([x["t_start"] for x in vlst])), 1),
                    "top_nodes": [nid for nid, _ in v_nodes.most_common(4)],
                    "small_sample": bool(vn < 6 or vms < 5),
                })
            variants.sort(key=lambda r: -r["count"])

            # Top exact raw signatures (reference only)
            raw_sig_cnt = Counter((x["sig_id"], x["sig_zh"], x["sig_en"]) for x in lst)
            top_combos = [
                {"sig_id": s[0], "sig_zh": s[1], "sig_en": s[2], "count": int(c)}
                for s, c in raw_sig_cnt.most_common(6)
            ]

            examples = [
                _fmt_example(x)
                for x in sorted(lst, key=lambda r: (not r["committed"], -len(r["utilities"]), r["t_start"]))[:30]
            ]

            out.append({
                "key": fam,
                "family": fam,
                "family_zh": FAMILY_META[fam]["zh"],
                "family_en": FAMILY_META[fam]["en"],
                "site": site,
                "sig_id": fam,
                "sig_zh": variants[0]["label_zh"] if variants else "",
                "sig_en": variants[0]["label_en"] if variants else "",
                "sig_nodes": top_nodes,
                "count": n,
                "committed_count": committed_n,
                "match_count": ms,
                "total_t_rounds": total_t_rounds,
                "team_match_count": match_cnt,
                "share_of_execs": round(slice_share, 3),
                "map_share_of_execs": round(map_share, 3),
                "win_rate": round(wins / n, 3),
                "plant_rate": round(plants / n, 3),
                "avg_smokes": round(float(np.mean([x["smokes"] for x in lst])), 1),
                "avg_molotovs": round(float(np.mean([x["molotovs"] for x in lst])), 1),
                "avg_flashes": round(float(np.mean([x["flashes"] for x in lst])), 1),
                "median_t": round(float(np.median([x["t_start"] for x in lst])), 1),
                "lift_vs_map": lift,
                "small_sample": bool(n < 8 or ms < 5),
                "variants": variants,
                "top_combos": top_combos,
                "examples": examples,
            })

        out.sort(key=lambda r: (r["site"] == "CTRL", -r["count"]))
        return out

    all_matches = {tr["match_key"] for tr in team_rounds}
    result: dict[str, Any] = {
        "__ALL__": _agg_slice(executes, len(team_rounds), len(all_matches)),
        "teams": {},
    }
    execs_by_team: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for e in executes:
        execs_by_team[e["team"]].append(e)
    for team, lst in sorted(execs_by_team.items()):
        if len(matches_by_team[team]) < 3:
            continue
        result["teams"][team] = _agg_slice(lst, rounds_by_team[team], len(matches_by_team[team]))
    return result


def _eval_tells_slice(
    tell_samples: list[dict[str, Any]],
    min_triggered: int = 15,
    min_pos: int = 8,
) -> dict[str, Any]:
    if not tell_samples:
        return {"targets": {}, "n_samples": 0, "n_exec_positives": 0, "n_matches": 0}

    targets = [
        ("SITE_A", "A 区爆弹（全部类型）", "Any A Execute"),
        ("SITE_B", "B 区爆弹（全部类型）", "Any B Execute"),
        ("A_SPLIT", "A 大小夹击", "A Split"),
        ("A_SHORT", "A 小爆弹", "A Short Execute"),
        ("A_LONG", "A 大爆弹", "A Long Execute"),
        ("B_SPLIT", "中路夹 B", "Mid-to-B Split"),
        ("B_TUNNEL", "B 洞爆弹", "B Tunnel Execute"),
    ]
    all_features = list(TELL_META.keys())
    all_matches = sorted({s["match_key"] for s in tell_samples})

    # Global 7-way honest fate distribution & conditional A:B baseline (across committed executes only)
    fate_keys = ("a_soon", "dry_hit_a", "b_soon", "dry_hit_b", "later_exec", "default_end", "save_time")

    def _sample_fate(s: dict[str, Any]) -> str:
        f = s.get("fate")
        if f in fate_keys:
            return f
        if s.get("is_exec"):
            return "a_soon" if s.get("site") == "A" else "b_soon"
        return "default_end"

    all_fates = Counter(_sample_fate(s) for s in tell_samples)
    n_all_s = max(1, len(tell_samples))
    overall_fate_rates = {k: round(all_fates.get(k, 0) / n_all_s, 3) for k in fate_keys}
    exec_a_cnt = all_fates.get("a_soon", 0)
    exec_b_cnt = all_fates.get("b_soon", 0)
    exec_ab_tot = max(1, exec_a_cnt + exec_b_cnt)
    ab_baseline = {
        "a_rate": round(exec_a_cnt / exec_ab_tot, 3),
        "b_rate": round(exec_b_cnt / exec_ab_tot, 3),
        "n_exec": exec_a_cnt + exec_b_cnt,
    }

    out: dict[str, Any] = {}
    for tid, t_zh, t_en in targets:
        if tid == "SITE_A":
            y = np.array([1 if s["site"] == "A" and s["is_exec"] else 0 for s in tell_samples], dtype=int)
        elif tid == "SITE_B":
            y = np.array([1 if s["site"] == "B" and s["is_exec"] else 0 for s in tell_samples], dtype=int)
        else:
            y = np.array([1 if s["target"] == tid and s["is_exec"] else 0 for s in tell_samples], dtype=int)

        n_total = len(y)
        n_pos = int(y.sum())
        baseline = float(n_pos / n_total) if n_total else 0.0
        if n_pos < min_pos or baseline <= 0:
            continue

        rows = []
        for fkey in all_features:
            mask = np.array([bool(s["features"].get(fkey, False)) for s in tell_samples], dtype=bool)
            triggered = int(mask.sum())
            if triggered < min_triggered:
                continue
            tp_idx = np.where(mask & (y == 1))[0]
            fp_idx = np.where(mask & (y == 0))[0]
            tp = len(tp_idx)
            fp = len(fp_idx)
            prec = tp / triggered
            recall = tp / n_pos
            lift = prec / baseline if baseline > 0 else 1.0
            trig_matches = {tell_samples[i]["match_key"] for i in np.where(mask)[0]}
            lomo_precs = []
            for mk in trig_matches:
                keep = mask & np.array([s["match_key"] != mk for s in tell_samples], dtype=bool)
                if keep.sum() > 0:
                    lomo_precs.append(float(y[keep].mean()))
            lomo_mean = float(np.mean(lomo_precs)) if lomo_precs else prec
            lomo_min = float(np.min(lomo_precs)) if lomo_precs else prec

            def _fmt_ex(indices: np.ndarray) -> list[dict[str, Any]]:
                out_ex = []
                seen_r: set[tuple[str, int]] = set()
                for i in indices:
                    s = tell_samples[int(i)]
                    rk = (s["match_key"], s["round"])
                    if rk in seen_r:
                        continue
                    seen_r.add(rk)
                    out_ex.append({
                        "match_key": s["match_key"],
                        "event": s["event"],
                        "team": s["team"],
                        "opponent": s["opponent"],
                        "round": s["round"],
                        "t_anchor": s["t_anchor"],
                        "replay_start": s["replay_start"],
                        "actual": s["target"],
                    })
                    if len(out_ex) >= 8:
                        break
                return out_ex

            lbl_zh, lbl_en, cat = TELL_META[fkey]
            trig_fates = Counter(_sample_fate(tell_samples[int(i)]) for i in np.where(mask)[0])
            fate_rates = {k: round(trig_fates.get(k, 0) / triggered, 3) for k in fate_keys}
            ex_a = trig_fates.get("a_soon", 0)
            ex_b = trig_fates.get("b_soon", 0)
            ex_tot = ex_a + ex_b
            ab_split = {
                "a_count": int(ex_a),
                "b_count": int(ex_b),
                "n_exec": int(ex_tot),
                "a_rate": round(ex_a / ex_tot, 3) if ex_tot > 0 else 0.0,
                "b_rate": round(ex_b / ex_tot, 3) if ex_tot > 0 else 0.0,
            }
            freq_rate = round(triggered / n_total, 3) if n_total else 0.0
            rows.append({
                "feature": fkey,
                "category": cat,
                "label_zh": lbl_zh,
                "label_en": lbl_en,
                "triggered": triggered,
                "freq_rate": freq_rate,
                "is_routine_default": bool(freq_rate >= 0.35 or cat == "context"),
                "fate_rates": fate_rates,
                "ab_split": ab_split,
                "tp": tp,
                "fp": fp,
                "precision": round(prec, 3),
                "recall": round(recall, 3),
                "baseline": round(baseline, 3),
                "lift": round(lift, 2),
                "match_count": len(trig_matches),
                "lomo_precision": round(lomo_mean, 3),
                "lomo_min_precision": round(lomo_min, 3),
                "small_sample": bool(triggered < 25 or len(trig_matches) < 6),
                "hit_examples": _fmt_ex(tp_idx),
                "fp_examples": _fmt_ex(fp_idx),
            })

        rows.sort(key=lambda r: (-r["lift"], -r["tp"]))
        lomo_auc = None
        if len(all_matches) >= 5 and n_pos >= 15:
            try:
                from sklearn.linear_model import LogisticRegression
                from sklearn.metrics import roc_auc_score

                x_mat = np.array(
                    [[1.0 if s["features"].get(f, False) else 0.0 for f in all_features] for s in tell_samples],
                    dtype=float,
                )
                groups = np.array([s["match_key"] for s in tell_samples])
                oof = np.zeros(len(y), dtype=float)
                folds = np.array([all_matches.index(g) % 5 for g in groups])
                for fold in range(5):
                    tr = folds != fold
                    te = folds == fold
                    if tr.sum() < 20 or te.sum() == 0 or y[tr].sum() < 5 or y[tr].sum() == tr.sum():
                        continue
                    clf = LogisticRegression(C=0.4, max_iter=500, class_weight="balanced")
                    clf.fit(x_mat[tr], y[tr])
                    oof[te] = clf.predict_proba(x_mat[te])[:, 1]
                if oof.std() > 1e-6:
                    lomo_auc = round(float(roc_auc_score(y, oof)), 3)
            except Exception:
                lomo_auc = None

        out[tid] = {
            "id": tid,
            "label_zh": t_zh,
            "label_en": t_en,
            "n_samples": n_total,
            "n_positives": n_pos,
            "baseline": round(baseline, 3),
            "grouped_5fold_auc": lomo_auc,
            "tells": rows,
        }

    return {
        "targets": out,
        "n_samples": len(tell_samples),
        "n_exec_positives": sum(1 for s in tell_samples if s["is_exec"]),
        "n_matches": len(all_matches),
        "overall_fate_rates": overall_fate_rates,
        "ab_baseline": ab_baseline,
    }


def evaluate_tells(tell_samples: list[dict[str, Any]]) -> dict[str, Any]:
    """Evaluate leak-free early tells map-wide and for teams with ≥6 matches."""
    base = _eval_tells_slice(tell_samples, min_triggered=15, min_pos=8)
    by_team: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for s in tell_samples:
        by_team[s["team"]].append(s)
    teams_out: dict[str, Any] = {}
    for team, lst in sorted(by_team.items()):
        m_cnt = len({s["match_key"] for s in lst})
        if m_cnt < 6:
            continue
        teams_out[team] = _eval_tells_slice(lst, min_triggered=8, min_pos=6)

    audit_policy = {
        "window_start_offset": -LOOKBACK_END_SECONDS,
        "window_end_offset": -LEAD_GAP_SECONDS,
        "lead_gap_seconds": LEAD_GAP_SECONDS,
        "lookback_seconds": LOOKBACK_END_SECONDS - LEAD_GAP_SECONDS,
        "included_utility_zh": [ALL_ANCHORS[k].label_zh for k in sorted(UPSTREAM_TELL_ANCHORS)],
        "included_utility_en": [ALL_ANCHORS[k].label_en for k in sorted(UPSTREAM_TELL_ANCHORS)],
        "excluded_utility_zh": [ALL_ANCHORS[k].label_zh for k in sorted(EXCLUDED_EXECUTE_ANCHORS)],
        "excluded_utility_en": [ALL_ANCHORS[k].label_en for k in sorted(EXCLUDED_EXECUTE_ANCHORS)],
    }
    return {
        **base,
        "lead_gap_seconds": LEAD_GAP_SECONDS,
        "lookback_seconds": LOOKBACK_END_SECONDS,
        "teams": teams_out,
        "audit_policy": audit_policy,
    }


def export_anchor_catalog() -> list[dict[str, Any]]:
    items = []
    for a in (*SMOKE_ANCHORS, *MOLOTOV_ANCHORS):
        rx, ry = world_to_radar(a.x, a.y)
        items.append({
            "id": a.id,
            "type": a.grenade_type,
            "label_zh": a.label_zh,
            "label_en": a.label_en,
            "x": rx,
            "y": ry,
            "region": a.region,
            "stage": "upstream" if a.id in UPSTREAM_TELL_ANCHORS else "execute",
        })
    return items


def build_index(compact_dir: Path, out_dir: Path) -> dict[str, Any]:
    manifest = json.loads((compact_dir / "manifest.json").read_text(encoding="utf-8"))
    all_executes: list[dict[str, Any]] = []
    all_samples: list[dict[str, Any]] = []
    all_team_rounds: list[dict[str, Any]] = []

    matches_meta = sorted(manifest["matches"].values(), key=lambda m: (m.get("date", ""), m["event"], m["match_key"]))
    for m in matches_meta:
        mdir = compact_dir / m["match_key"]
        if not (mdir / "rounds.parquet").is_file():
            continue
        ex, ts, tr = analyze_match(mdir, m)
        all_executes.extend(ex)
        all_samples.extend(ts)
        all_team_rounds.extend(tr)

    packages = build_packages(all_executes, all_team_rounds)
    tells = evaluate_tells(all_samples)

    by_event: Counter[str] = Counter(m["event"] for m in matches_meta)
    team_matches: dict[str, set[str]] = defaultdict(set)
    for m in matches_meta:
        team_matches[m["team_a"]].add(m["match_key"])
        team_matches[m["team_b"]].add(m["match_key"])
    teams_ranked = sorted(
        [
            {"team": t, "matches": len(ms), "t_rounds": sum(1 for r in all_team_rounds if r["team"] == t)}
            for t, ms in team_matches.items()
        ],
        key=lambda r: (-r["matches"], -r["t_rounds"], r["team"]),
    )

    fam_counts: Counter[str] = Counter(e["family"] for e in all_executes)
    fam_committed: Counter[str] = Counter(e["family"] for e in all_executes if e["committed"])
    families = [
        {
            "id": fid,
            "zh": FAMILY_META[fid]["zh"],
            "en": FAMILY_META[fid]["en"],
            "site": FAMILY_META[fid]["site"],
            "count": int(fam_counts.get(fid, 0)),
            "committed_count": int(fam_committed.get(fid, 0)),
        }
        for fid in ALL_FAMILIES
    ]

    summary = {
        "map": MAP_NAME,
        "map_label": "Dust2",
        "match_count": len(matches_meta),
        "round_count": sum(int(m["rounds"]) for m in matches_meta),
        "t_round_count": len(all_team_rounds),
        "grenade_count": sum(int(m["grenades"]) for m in matches_meta),
        "execute_burst_count": sum(1 for e in all_executes if e["family"] in EXEC_FAMILIES),
        "committed_execute_count": sum(1 for e in all_executes if e["family"] in EXEC_FAMILIES and e["committed"]),
        "long_ctrl_count": int(fam_counts.get("A_LONG_CTRL", 0)),
        "mid_default_count": int(fam_counts.get("MID_DEFAULT", 0)),
        "events": [{"event": k, "matches": int(v)} for k, v in by_event.most_common()],
        "teams": teams_ranked,
        "families": families,
        "anchors": export_anchor_catalog(),
        "navmesh_zh": NAVMESH_ZH,
        "matches": [
            {
                "match_key": m["match_key"],
                "event": m["event"],
                "date": m.get("date", ""),
                "team_a": m["team_a"],
                "team_b": m["team_b"],
                "rounds": m["rounds"],
                "score": m.get("final_score", [0, 0]),
                "source": m.get("source", ""),
            }
            for m in matches_meta
        ],
    }

    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    (out_dir / "packages.json").write_text(json.dumps(packages, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    (out_dir / "tells.json").write_text(json.dumps(tells, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return summary
