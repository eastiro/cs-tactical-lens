"""Tests for the FastAPI backend powering the React CS Tactical Lens workbench."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from api.main import app

client = TestClient(app)


def test_health_and_meta() -> None:
    assert client.get("/api/health").json() == {"status": "ok"}
    meta = client.get("/api/meta")
    assert meta.status_code == 200
    body = meta.json()
    assert len(body["maps"]) >= 7
    assert len(body["teams"]) >= 2
    assert body["match_count"] >= 1


def test_team_matrix() -> None:
    res = client.get("/api/matrix")
    assert res.status_code == 200
    body = res.json()
    assert len(body["maps"]) >= 7
    assert len(body["teams"]) >= 2


def test_playbook_returns_real_coordinates_and_compare_layer() -> None:
    res = client.get("/api/playbook?map=de_mirage&team=Falcons&side=T&economy=all&compare=Spirit")
    assert res.status_code == 200
    body = res.json()
    assert body["primary"]["filtered_rounds"] > 0
    assert len(body["primary"]["setups"]) > 0
    assert body["compare"] is not None
    assert body["compare"]["team"] == "Spirit"
    # Coordinate dots/zones require the local gitignored data/processed/ bundles.
    has_processed = Path("data/processed").is_dir() and any(Path("data/processed").iterdir())
    if has_processed:
        assert len(body["primary"]["dots"]) > 0
        assert len(body["primary"]["zones"]) > 0
        for d in body["primary"]["dots"][:20]:
            assert 0 <= d["x"] <= 1024
            assert 0 <= d["y"] <= 1024


def test_matches_search_deduplicates_and_puts_showcase_first() -> None:
    res = client.get("/api/matches?q=mirage")
    assert res.status_code == 200
    body = res.json()
    assert body["total"] >= 1
    assert body["items"][0]["is_showcase"] is True


def test_showcase_summary_includes_both_halves() -> None:
    res = client.get("/api/matches/showcase/summary")
    assert res.status_code == 200
    body = res.json()
    sides = {c["side_a"] for c in body["contacts"]}
    assert sides == {"T", "CT"}
    assert len(body["rounds"]) == 21


def test_showcase_round_replay_has_players_kills_curves_and_hud_rules() -> None:
    res = client.get("/api/matches/showcase/rounds/1?lang=en")
    assert res.status_code == 200
    body = res.json()
    assert len(body["players"]) == 10
    assert len(body["kills"]) > 0
    assert "mp9" in body["hudRules"]["primary"]
    assert "high explosive grenade" in body["hudRules"]["grenades"]
    assert len(body["curves"]["t"]) >= 2
    assert len(body["curves"]["ct"]) >= 2


def test_radar_png_served() -> None:
    res = client.get("/api/maps/de_mirage.png")
    assert res.status_code == 200
    assert res.headers["content-type"].startswith("image/png")
    assert len(res.content) > 10_000
