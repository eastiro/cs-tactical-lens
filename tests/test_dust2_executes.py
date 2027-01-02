"""Unit tests for de_dust2 execute archetypes, sub-variants, and anti-leakage early tells."""

from __future__ import annotations

import math

import pandas as pd
import pytest

from src.dust2_executes.catalog import UPSTREAM_TELL_ANCHORS
from src.dust2_executes.engine import (
    TELL_META,
    _build_signature,
    _classify_burst,
    evaluate_tells,
    match_anchor,
    world_to_radar,
)


def test_world_to_radar_dust2_bounds():
    rx, ry = world_to_radar(-433.2, 1621.8)
    assert math.isclose(rx, 464.3, abs_tol=0.5)
    assert math.isclose(ry, 367.5, abs_tol=0.5)


def test_match_anchor_identifies_core_smoke_and_rejects_far_points():
    mid = match_anchor("smoke", -430.0, 1625.0)
    assert mid is not None and mid.id == "sm_mid_doors"
    xbox = match_anchor("smoke", -295.0, 1435.0)
    assert xbox is not None and xbox.id == "sm_xbox"
    far = match_anchor("smoke", -2400.0, -500.0)
    assert far is None


def test_anti_leakage_excludes_site_execution_utility():
    banned_anchors = {
        "fl_b_site",
        "sm_b_tunnel",
        "sm_b_doors",
        "mol_b_doors_out",
        "mol_b_site",
        "mol_b_backplat",
        "mol_b_car",
        "fl_a_cross",
        "fl_short",
        "sm_long_cross",
        "mol_car",
        "mol_a_site",
        "mol_goose",
    }
    assert UPSTREAM_TELL_ANCHORS.isdisjoint(banned_anchors)
    banned_features = {"util_fl_b_1", "util_sm_b_tunnel", "util_mol_car", "util_sm_ct_spawn", "pos_short_late_2"}
    assert banned_features.isdisjoint(TELL_META.keys())


def test_build_signature_sorts_smokes_and_molotovs():
    util = [
        {"type": "molotov", "node_id": "mol_car"},
        {"type": "smoke", "node_id": "sm_long_cross"},
        {"type": "smoke", "node_id": "sm_ct_spawn"},
    ]
    sig_id, sig_zh, sig_en, ids = _build_signature(util)
    assert ids == ["sm_ct_spawn", "sm_long_cross", "mol_car"]
    assert sig_id == "sm_ct_spawn+sm_long_cross+mol_car"
    assert "烟:" in sig_zh and "火:" in sig_zh
    assert "S:" in sig_en and "M:" in sig_en


def test_classify_burst_separates_controls_and_routes_mid_to_b():
    empty_pos = pd.DataFrame(columns=["player", "side", "health", "seconds", "area"])
    mid_default = [
        {"node_id": "sm_mid_doors", "region": "MID_CTRL"},
        {"node_id": "sm_xbox", "region": "MID_CTRL"},
    ]
    fam, committed = _classify_burst(mid_default, empty_pos, 18.0, 21.0, None, None)
    assert fam == "MID_DEFAULT"
    assert committed is False

    # Long Cross + Car molly without pushing onto site -> A_LONG_CTRL (not A_LONG execute)
    long_take = [
        {"node_id": "sm_long_cross", "region": "A_EXEC"},
        {"node_id": "mol_car", "region": "A_EXEC"},
    ]
    fam_lc, comm_lc = _classify_burst(long_take, empty_pos, 32.0, 35.0, None, None)
    assert fam_lc == "A_LONG_CTRL"
    assert comm_lc is False

    # sm_ct_left + sm_ct_spawn MUST resolve to B_SPLIT even without plant info
    b_split_util = [
        {"node_id": "sm_ct_left", "region": "B_EXEC"},
        {"node_id": "sm_ct_spawn", "region": "A_EXEC"},
    ]
    fam_b, _ = _classify_burst(b_split_util, empty_pos, 38.0, 41.0, None, None)
    assert fam_b == "B_SPLIT"


def test_evaluate_tells_computes_exact_lift_and_lomo():
    samples = []
    # 16 positive SITE_B samples with util_sm_long_corner=True across 8 matches
    for i in range(16):
        samples.append({
            "match_key": f"m{i % 8}",
            "event": "E",
            "team": "T1",
            "opponent": "T2",
            "round": i + 1,
            "t_anchor": 22.0,
            "replay_start": 0.0,
            "target": "B_TUNNEL",
            "site": "B",
            "is_exec": True,
            "features": {"util_sm_long_corner": True, "pos_btun_3": True},
        })
    # 16 negative samples where util_sm_long_corner=True (precision = 0.50)
    for i in range(16):
        samples.append({
            "match_key": f"m{i % 8}",
            "event": "E",
            "team": "T1",
            "opponent": "T2",
            "round": 20 + i,
            "t_anchor": 32.0,
            "replay_start": 4.0,
            "target": "NONE",
            "site": "NONE",
            "is_exec": False,
            "features": {"util_sm_long_corner": True, "pos_btun_3": False},
        })
    # 68 negative samples with neither feature (total = 100, base = 0.16)
    for i in range(68):
        samples.append({
            "match_key": f"m{i % 8}",
            "event": "E",
            "team": "T1",
            "opponent": "T2",
            "round": 40 + i,
            "t_anchor": 66.0,
            "replay_start": 38.0,
            "target": "NONE",
            "site": "NONE",
            "is_exec": False,
            "features": {"util_sm_long_corner": False, "pos_btun_3": False},
        })

    res = evaluate_tells(samples)
    site_b = res["targets"]["SITE_B"]
    assert site_b["n_samples"] == 100
    assert site_b["n_positives"] == 16
    assert math.isclose(site_b["baseline"], 0.16, abs_tol=1e-3)
    lc_row = next(r for r in site_b["tells"] if r["feature"] == "util_sm_long_corner")
    assert lc_row["tp"] == 16
    assert lc_row["fp"] == 16
    assert lc_row["category"] == "utility"
    assert math.isclose(lc_row["precision"], 0.5, abs_tol=1e-3)
    assert math.isclose(lc_row["lift"], 0.5 / 0.16, abs_tol=0.02)
    assert lc_row["match_count"] == 8
    assert lc_row["small_sample"] is False
    assert len(lc_row["hit_examples"]) == 8
    assert len(lc_row["fp_examples"]) == 8


def test_dust2_api_endpoints_if_index_present():
    from pathlib import Path

    from fastapi.testclient import TestClient

    from api.main import app

    idx = Path("data/dust2_index/summary.json")
    if not idx.is_file():
        pytest.skip("dust2_index not built yet")
    client = TestClient(app)
    r_sum = client.get("/api/dust2/summary")
    assert r_sum.status_code == 200
    summary = r_sum.json()
    assert summary["map"] == "de_dust2"
    assert summary["match_count"] >= 39

    r_pkg = client.get("/api/dust2/packages?team=__ALL__")
    assert r_pkg.status_code == 200
    pkgs = r_pkg.json()["items"]
    assert len(pkgs) == 7
    assert len({p["key"] for p in pkgs}) == len(pkgs)
    assert all(not p["small_sample"] for p in pkgs)
    assert len(pkgs[0]["examples"]) > 0

    r_tells = client.get("/api/dust2/tells?target=SITE_B")
    assert r_tells.status_code == 200
    t_payload = r_tells.json()
    assert t_payload["lead_gap_seconds"] == 8.0
    assert t_payload["selected"]["n_positives"] > 0
    assert all(r["feature"] in TELL_META for r in t_payload["selected"]["tells"])


def test_dust2_compact_endpoints_if_present():
    from pathlib import Path

    from fastapi.testclient import TestClient

    from api.main import app

    idx = Path("data/dust2_index/summary.json")
    compact_dir = Path("data/dust2_compact")
    if not idx.is_file() or not compact_dir.is_dir() or not any(compact_dir.glob("*/meta.json")):
        pytest.skip("data/dust2_compact not present in CI")

    client = TestClient(app)
    pkgs = client.get("/api/dust2/packages?team=__ALL__").json()["items"]
    ex = pkgs[0]["examples"][0]
    t_payload = client.get("/api/dust2/tells?target=SITE_B").json()

    top_feat = t_payload["selected"]["tells"][0]["feature"]
    r_vis = client.get(f"/api/dust2/tell-visual?target=SITE_B&feature={top_feat}")
    assert r_vis.status_code == 200
    vis = r_vis.json()
    assert vis["target_site"] == "B"
    assert len(vis["tp_points"]) > 0

    r_rep = client.get(f"/api/dust2/replay/{ex['match_key']}/{ex['round']}?lang=zh")
    assert r_rep.status_code == 200
    rep = r_rep.json()
    assert rep["map"] == "de_dust2"
    assert len(rep["players"]) >= 5
    assert len(rep["utilities"]) > 0
