"""Unit tests for unified weapon rules, match catalog deduplication, and comparison filters."""

from __future__ import annotations

import pandas as pd

from src.i18n import set_language
from src.match_catalog import MatchCatalogEntry, filter_match_catalog, filter_profiles
from src.team_map_comparison import comparison_evidence, economy_breakdown
from src.weapons import (
    grenade_badge,
    hud_weapon_rules_payload,
    is_grenade,
    weapon_display_name,
    weapon_tier,
)


def test_weapons_cover_smgs_shotguns_and_he_aliases() -> None:
    assert weapon_tier("MP9") == "smg_shotgun"
    assert weapon_tier("MAC-10") == "smg_shotgun"
    assert weapon_tier("XM1014") == "smg_shotgun"
    assert weapon_tier("MAG-7") == "smg_shotgun"
    assert weapon_tier("Zeus x27") == "special"
    assert is_grenade("high explosive grenade")
    assert is_grenade("he grenade")
    assert is_grenade("hegrenade")
    assert grenade_badge("he grenade", english=True) == ("he", "HE")
    assert grenade_badge("high explosive grenade", english=False) == ("he", "雷")

    rules_en = hud_weapon_rules_payload(english=True)
    assert "mp9" in rules_en["primary"]
    assert "mac-10" in rules_en["primary"]
    assert "xm1014" in rules_en["primary"]
    assert "high explosive grenade" in rules_en["grenades"]


def test_weapon_display_name_tracks_active_language() -> None:
    set_language("zh")
    assert weapon_display_name("deagle") == "沙漠之鹰"
    set_language("en")
    assert weapon_display_name("deagle") == "Desert Eagle"
    set_language("zh")


def test_match_catalog_and_profile_filtering() -> None:
    entries = (
        MatchCatalogEntry(
            match_key="1|de_mirage", match_id="1", map_name="de_mirage",
            team_a="Falcons", team_b="FURIA", event="IEM Cologne 2026",
            date="2026-06-10", bundle_path="/a", has_local_bundle=True,
            source_profile_ids=("p1",),
        ),
        MatchCatalogEntry(
            match_key="2|de_dust2", match_id="2", map_name="de_dust2",
            team_a="Spirit", team_b="G2", event="IEM Cologne 2026",
            date="2026-06-11", bundle_path="", has_local_bundle=False,
            source_profile_ids=("p2",),
        ),
    )
    assert len(filter_match_catalog(entries, playable_only=True)) == 1
    assert len(filter_match_catalog(entries, playable_only=False)) == 2
    assert len(filter_match_catalog(entries, query="furia mirage", playable_only=True)) == 1
    assert len(filter_match_catalog(entries, team="Team Falcons", playable_only=True)) == 1
    assert len(filter_match_catalog(entries, map_name="de_dust2", playable_only=False)) == 1

    profiles = [
        {"id": "a", "team": "Falcons", "map": "de_mirage", "season": "S1", "match_count": 3, "eligible_samples": 30, "coverage_tier": "exploratory"},
        {"id": "b", "team": "Spirit", "map": "de_mirage", "season": "S1", "match_count": 6, "eligible_samples": 70, "coverage_tier": "standard"},
    ]
    ordered = filter_profiles(profiles, map_name="de_mirage")
    assert ordered[0]["id"] == "b"
    assert [p["id"] for p in filter_profiles(profiles, tier="standard")] == ["b"]


def test_comparison_sentinels_economy_breakdown_and_filters() -> None:
    df = pd.DataFrame([
        {"match_id": "m1", "event": "E1", "opponent": "G2", "date": "2026-01-01", "round": 1, "side": "T", "formation": "A1·B2·中2·匪家0", "sample_eligible": True, "contact_second": 25.0, "economy_label": "pistol"},
        {"match_id": "m1", "event": "E1", "opponent": "G2", "date": "2026-01-01", "round": 4, "side": "T", "formation": "A2·B1·中2·匪家0", "sample_eligible": True, "contact_second": 55.0, "economy_label": "full_buy"},
        {"match_id": "m2", "event": "E2", "opponent": "MOUZ", "date": "2026-01-02", "round": 5, "side": "T", "formation": "A2·B1·中2·匪家0", "sample_eligible": True, "contact_second": 32.0, "economy_label": "full_buy"},
    ])
    counts = economy_breakdown({"Falcons": df}, "T", ("pistol", "full_buy", "eco"))
    assert counts["all"]["Falcons"] == 3
    assert counts["pistol"]["Falcons"] == 1
    assert counts["full_buy"]["Falcons"] == 2
    assert counts["eco"]["Falcons"] == 0

    assert len(comparison_evidence({"Falcons": df}, "T", team="__both__", economy="all")) == 3
    assert len(comparison_evidence({"Falcons": df}, "T", team="两队", economy="full_buy")) == 2
    assert len(comparison_evidence({"Falcons": df}, "T", opponent="MOUZ")) == 1
    assert len(comparison_evidence({"Falcons": df}, "T", query="g2 r1")) == 1
    assert len(comparison_evidence({"Falcons": df}, "T", max_contact_second=35.0)) == 2
