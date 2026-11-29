from __future__ import annotations

import base64
import html
import json
import math
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from src.analytics import control_profile, control_snapshot, first_kill_summary
from src.awpy_adapter import load_normalized_bundle
from src.economy import ECONOMY_LABEL_ZH, ECONOMY_LABELS, classify_team_economy
from src.i18n import (
    LANGUAGE_LABELS,
    LANGUAGES,
    is_english,
    formation,
    get_language,
    bilingual_formatter,
    label,
    label_formatter,
    normalize_language,
    player_text,
    set_language,
    t,
)
from src.loadout_timeline import loadout_payload_for_round
from src.map_geometry import project_frame, radar_image_path
from src.replay import (
    UTILITY_LABELS,
    entry_conversion_summary,
    movement_trails,
    position_snapshot,
    round_kills,
    round_utility,
    score_after_round,
)
from src.round_timeline import build_round_timeline, render_round_timeline
from src.tactics import (
    AREA_GROUP,
    AREA_LABEL,
    ZONE_LABEL,
    build_tactical_findings,
    default_formation_summary,
    opening_contact_evidence,
    round_routes,
    rounds_for_side,
    shape_timeline,
    shape_transitions,
)
from src.team_map_comparison import (
    compare_opening_profiles,
    comparison_evidence,
    opening_profile_for_comparison,
)
from src.team_map_series import series_evidence_summary
from src.utility_efficiency import utility_efficiency_summary, utility_outcomes
from src.utility_labels import smoke_landing_annotations

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data" / "processed" / "furia-falcons-mirage"
SHOWCASE_BUNDLE_DIR = BASE_DIR / "data" / "showcase" / "furia-falcons-mirage"
T_COLOR = "#F0AA3C"
CT_COLOR = "#4DA3FF"
KILL_COLOR = "#FF5F65"
UTILITY_COLORS = {
    "smoke": "#AAB4C2",
    "flash": "#FFE47A",
    "molotov": "#FF7B3E",
    "he": "#8ED081",
    "decoy": "#B990FF",
}

WEAPON_NAMES = {
    "ak47": "AK-47",
    "awp": "AWP",
    "deagle": t('沙漠之鹰'),
    "elite": t('双持贝瑞塔'),
    "famas": "FAMAS",
    "fiveseven": "Five-SeveN",
    "galilar": "Galil AR",
    "glock": "Glock-18",
    "knife_m9_bayonet": t('M9 刺刀'),
    "m4a1": "M4A4",
    "m4a1_silencer": "M4A1-S",
    "mp7": "MP7",
    "tec9": "Tec-9",
    "usp_silencer": "USP-S",
}


def weapon_name(internal: str) -> str:
    return WEAPON_NAMES.get(internal, internal)


st.set_page_config(page_title="CS Tactical Lens", page_icon="◎", layout="wide")

# ──────────────────────────────────────────────────────────────────────
# VISUAL — V5 "Obsidian" 统一设计系统（assets/theme.css）
# 只改动布局、CSS、字体、间距、颜色、图标和响应式
# ──────────────────────────────────────────────────────────────────────
st.markdown(
    f"<style>{(BASE_DIR / 'assets' / 'theme.css').read_text(encoding='utf-8')}</style>",
    unsafe_allow_html=True,
)


@st.cache_data
def load_match(bundle_path: str | None = None):
    # Bump this marker whenever the normalized bundle schema changes so a
    # running Streamlit process cannot reuse a MatchData object from an older schema.
    _bundle_schema_version = 2
    del _bundle_schema_version
    path = Path(bundle_path) if bundle_path else DATA_DIR
    return load_normalized_bundle(path)


@st.cache_data
def radar_uri(map_name: str) -> str:
    encoded = base64.b64encode(radar_image_path(map_name).read_bytes()).decode("ascii")
    return f"data:image/png;base64,{encoded}"


@st.cache_data(show_spinner=False)
def tactical_findings(team: str, bundle_path: str | None = None):
    return build_tactical_findings(load_match(bundle_path), team)


@st.cache_data(show_spinner=False)
def utility_outcome_data(bundle_path: str | None = None) -> pd.DataFrame:
    return utility_outcomes(load_match(bundle_path))


_COVERAGE_TIER_LABELS = {
    "standard": "标准样本",
    "exploratory": "探索样本",
    "insufficient": "样本不足",
}
#: Coverage tiers are a display vocabulary, so they go through the label table
#: rather than the sentence catalog: the tier code stays the lookup key.
_COVERAGE_TIER_LABELS_EN = {
    "standard": "standard sample",
    "exploratory": "exploratory sample",
    "insufficient": "insufficient sample",
}


def coverage_tier_label(tier: str) -> str:
    """Human label for a coverage tier, in the active language."""
    table = _COVERAGE_TIER_LABELS_EN if is_english() else _COVERAGE_TIER_LABELS
    return table.get(tier, t('待评估') if is_english() else "待评估")


def _research_team_key(team: object) -> str:
    """Collapse display-only prefixes so one organisation is never self-compared."""
    value = str(team).strip().casefold()
    return value[5:] if value.startswith("team ") else value


def _research_profile_label(profile: dict[str, str | int]) -> str:
    """Keep the selector compact while making the evidence scope visible."""
    team = str(profile["team"])
    matches = int(profile["match_count"])
    tier = str(profile.get("coverage_tier", ""))
    if tier:
        return t('{} · {} 场 · {}', team, matches, coverage_tier_label(tier))
    return f"{team} · {profile['season']}"


def _profile_formatter(profiles: list[dict[str, str | int]]):
    """Build the selector labels once, in the language of this run.

    The labels are resolved here rather than inside ``format_func`` because
    Streamlit re-evaluates ``format_func`` outside the script thread when it
    resolves the widget index; reading the active language there would answer in
    the wrong language (and raise ``ValueError: ... is not in list``).
    """
    return {str(profile["id"]): _research_profile_label(profile) for profile in profiles}


def available_research_profiles() -> tuple[dict[str, str | int], ...]:
    """Discover only complete, locally auditable team-map series.

    A profile becomes selectable only when its manifest, metadata and opening
    sample artifacts are all present.  When the V4 corpus has the same
    organisation/map as an older hand-curated profile, the corpus version wins
    so a team cannot appear twice under two source-era names.
    """
    profiles: list[dict[str, str | int]] = []
    for manifest_path in sorted((BASE_DIR / "data" / "series").glob("*.json")):
        if manifest_path.name.endswith(".example.json"):
            continue
        series_dir = manifest_path.with_suffix("")
        metadata_path = series_dir / "series_metadata.json"
        samples_path = series_dir / "precontact_opening_samples.csv"
        profile_path = series_dir / "precontact_opening_profile.csv"
        if not (metadata_path.is_file() and samples_path.is_file() and profile_path.is_file()):
            continue
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        except (FileNotFoundError, json.JSONDecodeError, TypeError):
            continue
        team = str(manifest.get("team", "")).strip()
        map_name = str(manifest.get("map", "")).strip()
        if not team or not map_name:
            continue
        profiles.append(
            {
                "id": manifest_path.stem,
                "team": team,
                "map": map_name,
                "season": str(manifest.get("season", "")).strip(),
                "manifest": str(manifest_path),
                "series_dir": str(series_dir),
                "match_count": int(metadata.get("match_count", 0)),
                "eligible_samples": int(metadata.get("eligible_precontact_samples", 0)),
                "coverage_tier": str(manifest.get("coverage_tier", "")).strip(),
            }
        )
    corpus_keys = {
        (_research_team_key(profile["team"]), str(profile["map"]).casefold())
        for profile in profiles
        if str(profile["id"]).startswith("iem-cologne-2026-")
    }
    if corpus_keys:
        profiles = [
            profile for profile in profiles
            if str(profile["id"]).startswith("iem-cologne-2026-")
            or (_research_team_key(profile["team"]), str(profile["map"]).casefold()) not in corpus_keys
        ]
    return tuple(profiles)


@st.cache_data(show_spinner=False)
def load_research_series(
    series_dir_value: str,
) -> tuple[dict[str, object], pd.DataFrame, pd.DataFrame]:
    """Load one already-validated team-map profile without reparsing Demos."""
    series_dir = Path(series_dir_value)
    metadata = json.loads((series_dir / "series_metadata.json").read_text(encoding="utf-8"))
    samples = pd.read_csv(series_dir / "precontact_opening_samples.csv")
    profile = pd.read_csv(series_dir / "precontact_opening_profile.csv")
    return metadata, samples, profile


@st.cache_data(show_spinner=False)
def research_replay_bundle_index(manifest_paths: tuple[str, ...]) -> dict[str, str]:
    """Resolve evidence bundles for the currently selected research profiles."""
    index: dict[str, str] = {}
    for manifest_value in manifest_paths:
        manifest_path = Path(manifest_value)
        try:
            raw = json.loads(manifest_path.read_text(encoding="utf-8"))
        except (FileNotFoundError, json.JSONDecodeError):
            continue
        for entry in raw.get("matches", []):
            if not isinstance(entry, dict):
                continue
            match_id = str(entry.get("id", "")).strip()
            bundle_value = str(entry.get("bundle", "")).strip()
            if not match_id or not bundle_value:
                continue
            bundle = Path(bundle_value)
            if not bundle.is_absolute():
                bundle = (manifest_path.parent / bundle).resolve()
            if bundle.is_dir():
                index[match_id] = str(bundle)
    return index


@st.cache_data(show_spinner=False)
def _get_smoke_annotations(_data: object) -> pd.DataFrame:
    """Cache smoke landing annotations so they're not recomputed on every interaction."""
    return smoke_landing_annotations(_data)  # type: ignore[arg-type]


def fmt_time(seconds: float) -> str:
    value = max(0, int(seconds))
    return f"{value // 60}:{value % 60:02d}"


def render_dark_table(frame: pd.DataFrame, *, translate_headers: bool = True) -> None:
    """Render small evidence tables without relying on a canvas data grid.

    Columns are named in Chinese so the surrounding data code keeps one stable
    vocabulary; headers and cell values are translated here, which covers every
    table built from a ``rename(columns=...)`` without touching those mappings.
    """
    if is_english():
        if translate_headers:
            frame = frame.rename(columns={column: label(str(column)) for column in frame.columns})
        frame = frame.map(lambda cell: label(cell) if isinstance(cell, str) else cell)
    table = frame.fillna("—").to_html(
        index=False,
        border=0,
        classes="tactical-table",
        escape=True,
    )
    st.markdown(f'<div class="tactical-table-wrap">{table}</div>', unsafe_allow_html=True)


def zone_label_for_side(zone: str, side: str) -> str:
    if zone == "OTHER":
        return t('匪家') if side == "T" else t('警家')
    return label(ZONE_LABEL.get(zone, zone))


def zone_sequence_label(sequence: str, side: str) -> str:
    return " → ".join(
        zone_label_for_side(zone, side) for zone in sequence.split("→")
    )


ECONOMY_FILTER_OPTIONS = [ECONOMY_LABEL_ZH[label] for label in ECONOMY_LABELS
                          if label not in ("mixed", "unknown")]

#: Economy filter labels are built where the language is known (see the
#: interface-language block below), then used by the comparison sidebar.
ECONOMY_FILTER_LABELS: dict[str, str] = {}

_ECONOMY_TO_ENGLISH = {v: k for k, v in ECONOMY_LABEL_ZH.items()}

# Items to skip in economy evidence panel inventory display
# Observation seconds per economy label (as established by V3.2 data contract)
_OBSERVATION_SECONDS: dict[str, int] = {
    "pistol": 15,
    "full_buy": 20,
    "half_buy": 12,
    "force_buy": 15,
    "eco": 15,
}

def _obs_label(economy_label: str | None) -> str:
    sec = _OBSERVATION_SECONDS.get(economy_label, 20)
    return t('{} 秒', sec)


_INVENTORY_SKIP = {    "knife", "karambit", "m9 bayonet", "butterfly knife", "bayonet",
    "flip knife", "gut knife", "huntsman knife", "falchion knife",
    "shadow daggers", "navaja knife", "stiletto knife", "talon knife",
    "skeleton knife", "paracord knife", "survival knife", "nomad knife",
    "classic knife", "c4", "c4 explosive",
}


def jump_to_replay(round_num: int, second: float) -> None:
    """Widget callback: reopen a finding at its exact radar evidence."""
    st.session_state["_pending_screen"] = t('回放')
    st.session_state["selected_round"] = int(round_num)
    st.session_state[f"time_r{int(round_num)}"] = int(round(float(second)))


def jump_to_series_replay(bundle_path: str, round_num: int) -> None:
    """Open a concrete cross-series evidence row in its local bundle."""
    st.session_state["active_replay_bundle"] = bundle_path
    st.session_state.pop("manual_replay_bundle", None)
    # Navigation is applied before the next run's radio widget is created;
    # Streamlit otherwise rejects changing a widget key after instantiation.
    st.session_state["_pending_screen"] = t('回放')
    st.session_state["selected_round"] = int(round_num)
    st.session_state[f"time_r{int(round_num)}"] = 0


def radar_base(map_name: str, *, height: int = 676) -> go.Figure:
    fig = go.Figure(go.Image(source=radar_uri(map_name)))
    fig.update_xaxes(range=[0, 1024], visible=False, constrain="domain")
    fig.update_yaxes(range=[1024, 0], visible=False, scaleanchor="x", scaleratio=1)
    fig.update_layout(
        height=height,
        margin=dict(l=0, r=0, t=0, b=0),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="#0d1118",
        hoverlabel=dict(
            bgcolor="#171e28",
            bordercolor="#3d4756",
            font=dict(color="#e1e7ef", family="Inter, sans-serif", size=13),
        ),
        showlegend=False,
        dragmode="pan",
    )
    return fig


def add_player_traces(fig: go.Figure, frame: pd.DataFrame, *, labels: bool) -> None:
    for side, color in (("T", T_COLOR), ("CT", CT_COLOR)):
        rows = frame.loc[frame["side"] == side]
        if rows.empty:
            continue
        fig.add_trace(
            go.Scatter(
                x=rows.radar_x,
                y=rows.radar_y,
                mode="markers+text" if labels else "markers",
                text=rows.player,
                textposition="top center",
                textfont=dict(color="#e8edf4", size=11, family="Inter, sans-serif"),
                customdata=rows[["player", "team", "health", "area"]].to_numpy(),
                marker=dict(size=15, color=color, line=dict(width=2, color="#080b0f")),
                hovertemplate="<b>%{customdata[0]}</b><br>%{customdata[1]} · "
                + side
                + "<br>HP %{customdata[2]} · %{customdata[3]}<extra></extra>",
            )
        )


def replay_figure(
    data, round_num: int, second: float, layers: list[str], labels: bool
) -> go.Figure:
    fig = radar_base(data.map_name)

    if "移动轨迹" in layers:
        trails = project_frame(
            movement_trails(data, round_num, second), data.map_name
        )
        for (player, side), rows in trails.groupby(["player", "side"]):
            color = T_COLOR if side == "T" else CT_COLOR
            fig.add_trace(
                go.Scatter(
                    x=rows.radar_x,
                    y=rows.radar_y,
                    mode="lines",
                    line=dict(color=color, width=2),
                    opacity=0.3,
                    hoverinfo="skip",
                )
            )

    if "道具落点" in layers:
        utility = project_frame(
            round_utility(data, round_num, second), data.map_name
        )
        for utility_type, rows in utility.groupby("grenade_type"):
            color = UTILITY_COLORS.get(utility_type, "#cbd4df")
            fig.add_trace(
                go.Scatter(
                    x=rows.radar_x,
                    y=rows.radar_y,
                    mode="markers",
                    customdata=rows[
                        ["utility_label", "thrower", "team", "seconds"]
                    ].to_numpy(),
                    marker=dict(
                        size=11,
                        color=color,
                        symbol="circle-open",
                        line=dict(width=2, color=color),
                    ),
                    hovertemplate=t('<b>%{customdata[0]}落点</b><br>%{customdata[1]} · %{customdata[2]}<br>%{customdata[3]:.1f} 秒<extra></extra>'),
                )
            )

    if "击杀位置" in layers:
        kills = round_kills(data, round_num, second).copy()
        x_col = "victim_x" if "victim_x" in kills else "x"
        y_col = "victim_y" if "victim_y" in kills else "y"
        kills = project_frame(kills, data.map_name, x=x_col, y=y_col)
        if not kills.empty:
            fig.add_trace(
                go.Scatter(
                    x=kills.radar_x,
                    y=kills.radar_y,
                    mode="markers",
                    customdata=kills[
                        ["attacker", "victim", "weapon", "seconds"]
                    ].to_numpy(),
                    marker=dict(
                        size=[18 if first else 13 for first in kills.is_first_kill],
                        color=KILL_COLOR,
                        symbol="x",
                        line=dict(width=3, color=KILL_COLOR),
                    ),
                    hovertemplate=t('<b>%{customdata[0]} → %{customdata[1]}</b><br>%{customdata[2]} · %{customdata[3]:.1f} 秒<extra></extra>'),
                )
            )

    snapshot = project_frame(
        position_snapshot(data, round_num, second), data.map_name
    )
    add_player_traces(fig, snapshot, labels=labels)
    return fig


@st.cache_data(show_spinner=False)
def playback_payload(
    round_num: int,
    layers: tuple[str, ...],
    labels: bool,
    bundle_path: str | None = None,
    *,
    include_loadout: bool = False,
) -> dict[str, object]:
    """Compact 16 Hz samples; browser time is still driven by real wall-clock seconds."""
    data = load_match(bundle_path)
    positions = data.positions.loc[data.positions["round"] == round_num].sort_values("seconds").copy()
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
            "side": str(first.side),
            "path": [
                [round(float(row.seconds), 3), round(float(row.radar_x), 2), round(float(row.radar_y), 2), int(row.health)]
                for row in rows.itertuples()
            ],
        })

    utility_source = round_utility(data, round_num)
    utility_rows = project_frame(utility_source, data.map_name)
    utility_origins = project_frame(utility_source, data.map_name, x="throw_x", y="throw_y")
    if not utility_rows.empty:
        utility_rows["throw_radar_x"] = utility_origins["radar_x"].to_numpy()
        utility_rows["throw_radar_y"] = utility_origins["radar_y"].to_numpy()
    utilities = []
    if "道具落点" in layers:
        for row in utility_rows.itertuples():
            throw_second = float(row.seconds)
            land_second = getattr(row, "land_seconds", None)
            if land_second is None or pd.isna(land_second):
                distance = math.hypot(float(row.x) - float(row.throw_x), float(row.y) - float(row.throw_y))
                land_second = throw_second + min(2.5, max(0.35, distance / 900))
            effect_end = getattr(row, "effect_end_seconds", None)
            trajectory = []
            raw_trajectory = getattr(row, "trajectory", None)
            if isinstance(raw_trajectory, str) and raw_trajectory:
                trajectory_frame = pd.DataFrame(json.loads(raw_trajectory), columns=["seconds", "x", "y"])
                trajectory_frame = project_frame(trajectory_frame, data.map_name)
                trajectory = [
                    [round(float(point.seconds), 4), round(float(point.radar_x), 2), round(float(point.radar_y), 2)]
                    for point in trajectory_frame.itertuples()
                ]
            utilities.append({
                "t": round(throw_second, 3),
                "land": round(max(throw_second, float(land_second)), 3),
                "end": None if effect_end is None or pd.isna(effect_end) else round(float(effect_end), 3),
                "fromX": round(float(row.throw_radar_x), 2),
                "fromY": round(float(row.throw_radar_y), 2),
                "x": round(float(row.radar_x), 2),
                "y": round(float(row.radar_y), 2),
                "path": trajectory,
                "type": str(row.grenade_type),
                "label": str(row.utility_label),
                "thrower": str(row.thrower),
            })

    kill_rows = round_kills(data, round_num).copy()
    kill_x = "victim_x" if "victim_x" in kill_rows else "x"
    kill_y = "victim_y" if "victim_y" in kill_rows else "y"
    kill_rows = project_frame(kill_rows, data.map_name, x=kill_x, y=kill_y)
    kills = []
    if "击杀位置" in layers:
        kills = [
            {
                "t": round(float(row.seconds), 3),
                "x": round(float(row.radar_x), 2),
                "y": round(float(row.radar_y), 2),
                "attacker": str(row.attacker),
                "victim": str(row.victim),
                "weapon": weapon_name(str(row.weapon)),
                "first": bool(row.is_first_kill),
            }
            for row in kill_rows.itertuples()
        ]

    event_seconds = [item["land"] for item in utilities] + [item["t"] for item in kills]
    maximum = max(
        float(positions["seconds"].max()) if not positions.empty else 0,
        max(event_seconds, default=0),
    )
    round_row = data.rounds.loc[data.rounds["round"] == round_num].iloc[0]
    plant_second = round_row.get("bomb_plant_seconds")
    # Any replay with normalized loadout events gets the same OB-style HUD.
    # Evidence replay and manually opened replay must not have different
    # visual capabilities just because they entered through different pages.
    loadout_timeline = (
        loadout_payload_for_round(data.loadout_events, round_num)
        if include_loadout
        else {"available": False, "round": int(round_num), "events": []}
    )
    return {
        "round": int(round_num),
        "maximum": round(maximum, 3),
        "roundClock": 115,
        "bombPlant": None if pd.isna(plant_second) else round(float(plant_second), 3),
        "bombClock": 40,
        "players": players,
        "utilities": utilities,
        "kills": kills,
        "loadoutTimeline": loadout_timeline,
        "labels": bool(labels),
    }


def round_playback_html(
    round_num: int,
    layers: tuple[str, ...],
    labels: bool,
    start_second: float,
    bundle_path: str,
    *,
    include_loadout: bool = False,
) -> str:
    payload = playback_payload(round_num, layers, labels, bundle_path, include_loadout=include_loadout)
    payload_json = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    start = min(max(float(start_second), 0), float(payload["maximum"]))
    template = player_text('\n<!doctype html>\n<html lang="zh-CN">\n<head>\n<meta charset="utf-8">\n<style>\n  * { box-sizing: border-box; }\n  html, body { margin: 0; background: #05080d; color: #e9eff7; font-family: Inter, "Microsoft YaHei", sans-serif; overflow-x: hidden; overflow-y: auto; }\n  ::selection { background: rgba(86,226,164,.28); color: #f2fbf6; }\n  * { scrollbar-width: thin; scrollbar-color: #2b3646 transparent; }\n  .shell { width: 100%; padding: 0; }\n  .replay-grid { display: grid; grid-template-columns: minmax(0, 650px); grid-template-areas: \'map\'; justify-content: center; width: 100%; margin: 0 auto; }\n  .stage { grid-area: map; position: relative; width: 100%; aspect-ratio: 1; margin: 0; background: #0c121b; border: 1px solid rgba(151,173,203,.16); border-radius: 12px; overflow: hidden; box-shadow: 0 24px 60px -18px rgba(0,0,0,.55), inset 0 1px 0 rgba(255,255,255,.03); }\n  .stage::before { content: \'\'; position: absolute; inset: 0 0 auto 0; height: 1px; background: linear-gradient(90deg, rgba(86,226,164,.5), rgba(77,163,255,.2) 45%, transparent 78%); z-index: 2; pointer-events: none; }\n  canvas { display: block; width: 100%; height: 100%; }\n  .badge { position: absolute; top: 10px; left: 10px; padding: 5px 9px; background: rgba(5,8,13,.88); border: 1px solid rgba(151,173,203,.22); border-radius: 5px; color: #dbe3ec; font: 600 11px ui-monospace, Consolas, monospace; font-variant-numeric: tabular-nums; backdrop-filter: blur(6px); }\n  .controls { display: grid; grid-template-columns: auto auto minmax(0,1fr); align-items: center; gap: 8px; width: min(100%, 650px); margin: 10px auto 0; }\n  button { height: 34px; padding: 0 13px; border: 1px solid rgba(151,173,203,.22); border-radius: 7px; background: linear-gradient(180deg,#131f2b,#0e1721); color: #e9eff7; font-weight: 650; cursor: pointer; transition: border-color .14s ease, background .14s ease, transform .14s ease; }\n  button:hover { transform: translateY(-1px); }\n  button:hover, button.active { border-color: rgba(86,226,164,.55); background: linear-gradient(180deg,#182733,#12202b); }\n  button.active { box-shadow: 0 0 0 1px rgba(86,226,164,.18) inset; }\n  .speeds { display: flex; gap: 4px; }\n  .speeds button { padding: 0 9px; color: #8f9bad; font: 600 11px ui-monospace, Consolas, monospace; }\n  .speeds button.active { color: #d9f5e7; }\n  .timeline-panel { min-width: 0; }\n  .timeline-track { position: relative; height: 22px; display: flex; align-items: center; }\n  input[type=range] { position: relative; z-index: 2; width: 100%; height: 6px; margin: 0; appearance: none; border-radius: 999px; background: linear-gradient(to right,#56e2a4 0%,#56e2a4 0%,#28313f 0%,#28313f 100%); cursor: pointer; }\n  input[type=range]::-webkit-slider-thumb { appearance: none; width: 14px; height: 14px; border-radius: 50%; border: 2px solid #e4f6ec; background: #56e2a4; box-shadow: 0 0 0 4px rgba(86,226,164,.16); }\n  .markers { position: absolute; z-index: 3; left: 7px; right: 7px; top: 0; height: 6px; pointer-events: none; }\n  .marker { position: absolute; width: 5px; height: 5px; padding: 0; min-width: 0; border: 0; border-radius: 50%; transform: translateX(-50%); pointer-events: auto; transition: transform .12s ease; }\n  .marker.kill { background: #ff5f65; box-shadow: 0 0 0 2px rgba(255,95,101,.16); }\n  .marker.utility { background: #f0aa3c; box-shadow: 0 0 0 2px rgba(240,170,60,.13); }\n  .marker.kill:hover { background: #ff5f65; transform: translateX(-50%) scale(1.6); }\n  .marker.utility:hover { background: #f0aa3c; transform: translateX(-50%) scale(1.6); }\n  .timeline-meta { display: flex; align-items: center; justify-content: space-between; margin-top: 3px; gap: 12px; font-family: ui-monospace,Consolas,monospace; font-variant-numeric: tabular-nums; }\n  .video-time { color: #eef4fb; font-size: 12px; font-weight: 750; white-space: nowrap; }\n  .video-time .total { color: #78869a; font-weight: 600; }\n  .clock { color: #9eabbc; font-size: 11px; font-weight: 700; white-space: nowrap; }\n  .hint { width: min(100%, 650px); margin: 8px auto 0; color: #596779; font: 10px ui-monospace, Consolas, monospace; text-align: right; }\n\n  /* Dynamic OB HUD — use the otherwise-empty flanks as readable equipment cards. */\n  .hud-col { display: none; flex-direction: column; min-width: 0; border-radius: 10px; overflow: hidden; border: 1px solid rgba(151,173,203,.12); box-shadow: 0 18px 46px -18px rgba(0,0,0,.5); }\n  .replay-grid.hud-visible { grid-template-columns: minmax(250px,.86fr) minmax(460px,700px) minmax(250px,.86fr); grid-template-areas: \'t map ct\'; gap: 14px; width: min(100%, 1360px); align-items: stretch; }\n  .replay-grid.hud-visible .hud-col { display: flex; }\n  .hud-col.t { grid-area: t; }\n  .hud-col.ct { grid-area: ct; }\n  .hud-col.t { border-left: 3px solid #f0aa3c; }\n  .hud-col.ct { border-right: 3px solid #4da3ff; }\n  .hud-col-header { font: 700 0.68rem ui-monospace,Consolas,monospace; letter-spacing: 0.16em; text-transform: uppercase; padding: 9px 12px; color: #c8d3e0; background: rgba(10,16,24,.95); border-bottom: 1px solid rgba(151,173,203,.16); }\n  .hud-col.t .hud-col-header { color: #ffd48f; }\n  .hud-col.ct .hud-col-header { text-align: right; color: #a9d1ff; }\n  .hud-player { display: flex; flex-direction: column; gap: 4px; padding: 8px 12px; border-bottom: 1px solid rgba(151,173,203,.08); min-height: 66px; justify-content: center; background: linear-gradient(90deg,rgba(18,26,37,.92),rgba(11,16,23,.75)); transition: background .2s ease; }\n  .hud-col.ct .hud-player { background: linear-gradient(270deg,rgba(18,26,37,.92),rgba(11,16,23,.75)); }\n  .hud-player:last-child { border-bottom: none; }\n  .hud-row1 { display: flex; align-items: center; gap: 9px; min-height: 1.35rem; }\n  .hud-row2 { display: flex; align-items: center; gap: 5px; min-height: 1.35rem; flex-wrap: wrap; }\n  .hud-row3 { display: flex; align-items: center; gap: 8px; min-height: 1rem; }\n  .hud-col.ct .hud-row1, .hud-col.ct .hud-row2, .hud-col.ct .hud-row3 { justify-content: flex-end; }\n  .hp-name { font-weight: 800; color: #f3f7fb; font-size: 0.84rem; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; max-width: 100%; flex-shrink: 1; min-width: 0; }\n  .hp-weapon { font-weight: 700; color: #d7e1eb; font-size: 0.76rem; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; flex-shrink: 0; max-width: 58%; margin-left: auto; }\n  .hud-col.ct .hp-weapon { margin-left: 0; margin-right: auto; order: -1; }\n  .hud-utility { display: inline-flex; align-items: center; min-height: 19px; padding: 1px 5px; border: 1px solid #303c4c; border-radius: 3px; background: #141c26; color: #dce5ef; font: 700 0.65rem ui-monospace,Consolas,monospace; white-space: nowrap; }\n  .hud-utility.smoke { border-color: #697789; color: #d5dde6; }\n  .hud-utility.flash { border-color: #d7b54a; color: #ffe68a; }\n  .hud-utility.he { border-color: #5e9d78; color: #9ee2b9; }\n  .hud-utility.fire { border-color: #c86e42; color: #ffad7c; }\n  .hud-utility.decoy { border-color: #9271bd; color: #c9a9f4; }\n  .hp-armor, .hp-equip, .hp-account { color: #aeb9c8; font: 0.67rem ui-monospace,Consolas,monospace; white-space: nowrap; }\n  .hp-equip { color: #c5d1df; }\n  .hp-account { color: #8f9bad; margin-left: auto; }\n  .hud-col.ct .hp-account { margin-left: 0; margin-right: auto; }\n  .hud-player.dead { background: rgba(11, 16, 23, 0.45); }\n  .hud-player.dead .hp-name { color: #b7c3d1; }\n  .hud-player.dead .hp-weapon, .hud-player.dead .hud-utility, .hud-player.dead .hp-armor { color: #718096; }\n  .hud-player.dead .hp-account { color: #aeb9c8; }\n  .hud-c4 { color: #ff5f65; font-weight: 700; font-size: 0.66rem; }\n  .hud-note { display: none; width: min(100%,1360px); margin: 5px auto 0; color: #aeb9c8; font: 0.66rem ui-monospace,Consolas,monospace; padding: 2px 8px; text-align: right; }\n  .hud-note.visible { display: block; }\n\n  @media (max-width: 980px) {\n    .replay-grid.hud-visible { grid-template-columns: minmax(0,650px); grid-template-areas: \'t\' \'map\' \'ct\'; gap: 4px; width: min(100%,650px); }\n    .hud-col.ct { border-right: 0; border-left: 3px solid #4da3ff; }\n    .hud-col.ct .hud-col-header { text-align: left; }\n    .hud-col.ct .hud-row1, .hud-col.ct .hud-row2, .hud-col.ct .hud-row3 { justify-content: flex-start; }\n    .hud-col.ct .hp-weapon { margin-right: 0; margin-left: auto; order: 0; }\n    .hud-col.ct .hp-account { margin-right: 0; margin-left: auto; }\n  }\n</style>\n</head>\n<body>\n<div class="shell">\n  <div class="replay-grid" id="replay_grid">\n    <div class="hud-col t" id="hud_t"><div class="hud-col-header">T</div></div>\n    <div class="stage">\n      <canvas id="radar" width="1024" height="1024"></canvas>\n      <div class="badge" id="badge">R__ROUND__ · 0:00</div>\n    </div>\n    <div class="hud-col ct" id="hud_ct"><div class="hud-col-header">CT</div></div>\n  </div>\n  <div class="hud-note" id="hud_note">装备与道具随本回合 Demo 记录更新；余额为冻结结束快照。</div>\n  <div class="controls">\n    <button id="toggle">▶ 播放</button>\n    <div class="speeds">\n      <button data-speed="0.5">0.5×</button>\n      <button class="active" data-speed="1">1×</button>\n      <button data-speed="2">2×</button>\n    </div>\n    <div class="timeline-panel">\n      <div class="timeline-track">\n        <input id="timeline" type="range" min="0" max="__MAX__" step="0.01" value="__START__" aria-label="播放进度">\n        <div class="markers" id="markers"></div>\n      </div>\n      <div class="timeline-meta">\n        <div class="video-time"><span id="elapsed">0:00</span><span class="total"> / <span id="total">0:00</span></span></div>\n        <div class="clock" id="clock">比赛时钟 · 回合 1:55.00</div>\n      </div>\n    </div>\n  </div>\n  <div class="hint">红点 = 击杀 · 开启道具图层后显示金点 · 点击标记跳转 · 1× = 现实 1 秒</div>\n</div>\n<script>\nconst DATA = __PAYLOAD__;\nconst COLORS = {T:\'#f0aa3c\', CT:\'#4da3ff\', kill:\'#ff5f65\', smoke:\'#aab4c2\', flash:\'#ffe47a\', molotov:\'#ff7b3e\', he:\'#8ed081\', decoy:\'#b990ff\'};\nconst canvas = document.getElementById(\'radar\');\nconst ctx = canvas.getContext(\'2d\');\nconst smokeLayer = document.createElement(\'canvas\');\nsmokeLayer.width = 1024; smokeLayer.height = 1024;\nconst smokeCtx = smokeLayer.getContext(\'2d\');\nconst timeline = document.getElementById(\'timeline\');\nconst toggle = document.getElementById(\'toggle\');\nconst clock = document.getElementById(\'clock\');\nconst badge = document.getElementById(\'badge\');\nconst elapsed = document.getElementById(\'elapsed\');\nconst total = document.getElementById(\'total\');\nconst markers = document.getElementById(\'markers\');\nconst radar = new Image();\nradar.src = \'__RADAR__\';\nlet current = __START__;\nlet speed = 1;\nlet playing = false;\nlet previousStamp = null;\nlet raf = null;\n\n/* ── OB HUD helpers ── */\nconst HUD_SKIP=new Set([\'knife\',\'karambit\',\'m9 bayonet\',\'butterfly knife\',\'bayonet\',\'flip knife\',\'gut knife\',\'huntsman knife\',\'falchion knife\',\'shadow daggers\',\'navaja knife\',\'stiletto knife\',\'talon knife\',\'skeleton knife\',\'paracord knife\',\'survival knife\',\'nomad knife\',\'classic knife\']);\nconst HUD_GREN={\'smoke grenade\':[\'烟\',\'smoke\'],\'flashbang\':[\'闪\',\'flash\'],\'high explosive grenade\':[\'雷\',\'he\'],\'molotov\':[\'火\',\'fire\'],\'incendiary\':[\'火\',\'fire\'],\'decoy\':[\'诱\',\'decoy\']};\nconst HUD_RIFLE=new Set([\'ak-47\',\'m4a4\',\'m4a1-s\',\'awp\',\'famas\',\'galil ar\',\'aug\',\'sg 553\',\'ssg 08\',\'scar-20\',\'g3sg1\']);\nconst HUD_PISTOL=new Set([\'usp-s\',\'usp\',\'p2000\',\'glock-18\',\'dual berettas\',\'p250\',\'cz75-auto\',\'five-seven\',\'tec-9\',\'desert eagle\',\'r8 revolver\']);\nfunction hudPlayersAt(events,t){const r={};for(const e of events)if(e.seconds<=t)r[e.player]=e;return Object.values(r);}\nfunction hudWeapon(inv){let p=\'\',s=\'\',c4=false;for(const x of inv){const l=x.toLowerCase().trim();if(l===\'c4 explosive\'||l===\'c4\'){c4=true;continue}if(HUD_SKIP.has(l))continue;if(HUD_RIFLE.has(l))p=x;else if(!s&&HUD_PISTOL.has(l))s=x;}let o=p||s||\'—\';if(c4)o+=\' <span class=hud-c4>C4</span>\';return o;}\nfunction hudGrens(inv){const c={};for(const x of inv){const a=HUD_GREN[x.toLowerCase().trim()];if(a){const k=a[0]+\'|\'+a[1];c[k]=(c[k]||0)+1;}}return Object.keys(c).sort().map(k=>{const [label,kind]=k.split(\'|\');return \'<span class="hud-utility \'+kind+\'">\'+label+\' ×\'+c[k]+\'</span>\';}).join(\'\');}\nfunction hudArmor(s){const r=[];if(s.armor!=null)r.push(\'甲\'+s.armor);if(s.has_helmet)r.push(\'头\');if(s.has_defuser)r.push(\'钳\');return r.join(\' · \')||\'\';}\nfunction hudCash(s){return s.freeze_account!=null?\'$\'+s.freeze_account:\'\';}\nfunction hudRender(t){if(!DATA.loadoutTimeline.available)return;const ps=hudPlayersAt(DATA.loadoutTimeline.events,t);const g={t:[],ct:[]};for(const p of ps)(g[p.side===\'T\'?\'t\':\'ct\']||g.t).push(p);[\'t\',\'ct\'].forEach(s=>{const col=document.getElementById(\'hud_\'+s);let html=\'<div class=hud-col-header>\'+(s===\'t\'?\'TERRORIST\':\'CT\')+\'</div>\';for(const p of g[s]){const inv=p.inventory||[];const alive=inv.length>0;const nm=p.player.replace(/[<>&"\']/g,function(m){return{\'<\':\'&lt;\',\'>\':\'&gt;\',\'&\':\'&amp;\',\'"\':\'&quot;\',"\'":\'&#39;\'}[m]||m;});html+=\'<div class=hud-player\'+(alive?\'\':\' dead\')+\'><div class=hud-row1><span class=hp-name title="\'+nm+\'">\'+nm+\'</span><span class=hp-weapon>\'+(alive?hudWeapon(inv):\'—\')+\'</span></div><div class=hud-row2>\';if(alive){const gr=hudGrens(inv);if(gr)html+=gr;}html+=\'</div><div class=hud-row3>\';if(alive){const ar=hudArmor(p);if(ar)html+=\'<span class=hp-armor>\'+ar+\'</span>\';if(p.current_equip_value!=null)html+=\'<span class=hp-equip>装 $\'+p.current_equip_value+\'</span>\';}const ac=hudCash(p);if(ac)html+=\'<span class=hp-account>余 \'+ac+\'</span>\';html+=\'</div></div>\';}col.innerHTML=html;});document.getElementById(\'replay_grid\').classList.add(\'hud-visible\');document.getElementById(\'hud_note\').classList.add(\'visible\');}\n\nfunction formatTime(value, decimals=true) {\n  const minutes = Math.floor(value / 60);\n  const seconds = value - minutes * 60;\n  return minutes + \':\' + seconds.toFixed(decimals ? 2 : 0).padStart(decimals ? 5 : 2, \'0\');\n}\n\nfunction formatVideoTime(value) {\n  const whole = Math.max(0, Math.floor(value + .001));\n  return Math.floor(whole / 60) + \':\' + String(whole % 60).padStart(2, \'0\');\n}\n\nfunction buildMarkers() {\n  const events = [\n    ...DATA.kills.map(item => ({t:item.t, kind:\'kill\', label:item.attacker+\' 击杀 \'+item.victim})),\n    ...DATA.utilities.map(item => ({t:item.t, kind:\'utility\', label:item.thrower+\' 投出\'+item.label})),\n  ].sort((a,b) => a.t-b.t);\n  for (const event of events) {\n    const marker = document.createElement(\'button\');\n    marker.className = \'marker \' + event.kind;\n    marker.style.left = (event.t / Math.max(.01, DATA.maximum) * 100) + \'%\';\n    marker.title = formatTime(event.t, false) + \' · \' + event.label;\n    marker.setAttribute(\'aria-label\', marker.title);\n    marker.addEventListener(\'click\', () => { current=event.t; previousStamp=null; render(); });\n    markers.appendChild(marker);\n  }\n}\n\nfunction sample(path, time) {\n  if (!path.length || time < path[0][0]) return null;\n  let lo = 0, hi = path.length - 1;\n  while (lo < hi) {\n    const mid = Math.ceil((lo + hi) / 2);\n    if (path[mid][0] <= time) lo = mid; else hi = mid - 1;\n  }\n  const a = path[lo];\n  const b = path[Math.min(lo + 1, path.length - 1)];\n  if (a[3] <= 0) return null;\n  const span = Math.max(b[0] - a[0], 0.0001);\n  const ratio = Math.max(0, Math.min(1, (time - a[0]) / span));\n  return {x: a[1] + (b[1] - a[1]) * ratio, y: a[2] + (b[2] - a[2]) * ratio, hp: a[3]};\n}\n\nfunction drawTrail(player, time) {\n  const start = Math.max(0, time - 3.5);\n  const points = player.path.filter(p => p[0] >= start && p[0] <= time && p[3] > 0);\n  if (points.length < 2) return;\n  ctx.beginPath(); ctx.moveTo(points[0][1], points[0][2]);\n  for (const point of points.slice(1)) ctx.lineTo(point[1], point[2]);\n  ctx.strokeStyle = player.side === \'T\' ? \'rgba(240,170,60,.42)\' : \'rgba(77,163,255,.42)\';\n  ctx.lineWidth = 3; ctx.stroke();\n}\n\nfunction drawUtilityIcon(type, x, y, rotation=0) {\n  ctx.save(); ctx.translate(x, y); ctx.rotate(rotation);\n  const color = COLORS[type] || \'#cbd4df\';\n  ctx.lineCap = \'round\'; ctx.lineJoin = \'round\'; ctx.lineWidth = 3;\n  ctx.strokeStyle = \'#071018\'; ctx.fillStyle = color;\n  if (type === \'flash\') {\n    ctx.beginPath(); ctx.arc(0, 0, 7, 0, Math.PI * 2); ctx.fill(); ctx.stroke();\n    ctx.strokeStyle = color; ctx.lineWidth = 2;\n    for (let i=0; i<4; i++) { const a=i*Math.PI/2; ctx.beginPath(); ctx.moveTo(Math.cos(a)*10,Math.sin(a)*10); ctx.lineTo(Math.cos(a)*14,Math.sin(a)*14); ctx.stroke(); }\n  } else if (type === \'molotov\') {\n    ctx.fillStyle = \'#d9e1ea\'; ctx.strokeStyle = \'#071018\';\n    ctx.fillRect(-4,-8,8,15); ctx.strokeRect(-4,-8,8,15);\n    ctx.beginPath(); ctx.moveTo(-3,-8); ctx.lineTo(-3,-12); ctx.lineTo(3,-12); ctx.lineTo(3,-8); ctx.stroke();\n    ctx.fillStyle = color; ctx.beginPath(); ctx.arc(0,-14,4,0,Math.PI*2); ctx.fill();\n  } else {\n    ctx.beginPath(); ctx.roundRect(-7,-9,14,18,5); ctx.fill(); ctx.stroke();\n    ctx.strokeStyle = \'#071018\'; ctx.beginPath(); ctx.moveTo(-4,-3); ctx.lineTo(4,-3); ctx.moveTo(-4,3); ctx.lineTo(4,3); ctx.stroke();\n    ctx.strokeStyle = color; ctx.beginPath(); ctx.moveTo(3,-10); ctx.lineTo(8,-14); ctx.lineTo(11,-10); ctx.stroke();\n  }\n  ctx.restore();\n}\n\nfunction projectilePosition(item, time) {\n  const path=item.path || [];\n  if (!path.length) {\n    const progress=Math.max(0,Math.min(1,(time-item.t)/Math.max(.01,item.land-item.t)));\n    return {x:item.fromX+(item.x-item.fromX)*progress,y:item.fromY+(item.y-item.fromY)*progress};\n  }\n  let lo=0, hi=path.length-1;\n  while(lo<hi){const mid=Math.ceil((lo+hi)/2);if(path[mid][0]<=time)lo=mid;else hi=mid-1;}\n  const a=path[lo], b=path[Math.min(lo+1,path.length-1)];\n  const ratio=Math.max(0,Math.min(1,(time-a[0])/Math.max(.0001,b[0]-a[0])));\n  return {x:a[1]+(b[1]-a[1])*ratio,y:a[2]+(b[2]-a[2])*ratio};\n}\n\nfunction drawProjectile(item, time) {\n  const point=projectilePosition(item,time), priorPoint=projectilePosition(item,Math.max(item.t,time-.12));\n  const x=point.x, y=point.y, px=priorPoint.x, py=priorPoint.y;\n  ctx.save(); ctx.globalAlpha = .55; ctx.strokeStyle = COLORS[item.type] || \'#cbd4df\'; ctx.lineWidth = 3;\n  ctx.beginPath(); ctx.moveTo(px,py); ctx.lineTo(x,y); ctx.stroke(); ctx.restore();\n  drawUtilityIcon(item.type, x, y, (time-item.t) * Math.PI * 3);\n}\n\nfunction drawSmoke(item, age, target=ctx) {\n  const duration = item.end === null ? 20 : Math.max(.1, item.end-item.land);\n  if (age > duration) return;\n  const grow = Math.min(1, age / .7);\n  const fade = age > duration-1.5 ? (duration-age)/1.5 : 1;\n  target.save(); target.globalAlpha = Math.max(0, fade) * .78;\n  for (let i=0; i<13; i++) {\n    const angle = i * 2.399 + item.x * .001;\n    const ring = i === 0 ? 0 : 11 + (i%4)*5;\n    const wobble = Math.sin(age*1.6+i)*2;\n    target.beginPath(); target.arc(item.x+Math.cos(angle)*(ring+wobble)*grow, item.y+Math.sin(angle)*(ring+wobble)*grow, (14+(i%3)*4)*grow, 0, Math.PI*2);\n    target.fillStyle = i%2 ? \'#8f9aa8\' : \'#b7c0cb\'; target.fill();\n  }\n  target.strokeStyle=\'rgba(225,231,239,.5)\'; target.lineWidth=2; target.beginPath(); target.arc(item.x,item.y,38*grow,0,Math.PI*2); target.stroke(); target.restore();\n}\n\nfunction drawSmokeLayer(time) {\n  smokeCtx.clearRect(0,0,1024,1024);\n  for (const smoke of DATA.utilities) {\n    if (smoke.type===\'smoke\' && time>=smoke.land) drawSmoke(smoke,time-smoke.land,smokeCtx);\n  }\n  // Valve describes this as a brief clearing but does not publish an exact\n  // duration. Current in-game observations are roughly 2–3 seconds: the hole\n  // opens quickly, remains usable, then the volume visibly refills.\n  const heSmokeOpen = 0.18;\n  const heSmokeHold = 1.75;\n  const heSmokeRefill = 0.65;\n  const heSmokeTotal = heSmokeOpen + heSmokeHold + heSmokeRefill;\n  for (const grenade of DATA.utilities) {\n    if (grenade.type!==\'he\') continue;\n    const age=time-grenade.land;\n    if (age<0 || age>heSmokeTotal) continue;\n    let openness;\n    if (age < heSmokeOpen) {\n      const p = age / heSmokeOpen;\n      openness = 1 - Math.pow(1 - p, 3);\n    } else if (age < heSmokeOpen + heSmokeHold) {\n      openness = 1;\n    } else {\n      const p = (age - heSmokeOpen - heSmokeHold) / heSmokeRefill;\n      openness = 1 - p * p * (3 - 2 * p);\n    }\n    const radius=50*Math.max(0,openness);\n    smokeCtx.save(); smokeCtx.globalCompositeOperation=\'destination-out\';\n    const hole=smokeCtx.createRadialGradient(grenade.x,grenade.y,0,grenade.x,grenade.y,Math.max(1,radius));\n    hole.addColorStop(0,\'rgba(0,0,0,1)\'); hole.addColorStop(.68,\'rgba(0,0,0,.96)\'); hole.addColorStop(1,\'rgba(0,0,0,0)\');\n    smokeCtx.fillStyle=hole; smokeCtx.beginPath(); smokeCtx.arc(grenade.x,grenade.y,Math.max(1,radius),0,Math.PI*2); smokeCtx.fill(); smokeCtx.restore();\n  }\n  ctx.drawImage(smokeLayer,0,0);\n}\n\nfunction drawFire(item, age) {\n  const duration = item.end === null ? 7 : Math.max(.1, item.end-item.land);\n  if (age > duration) return;\n  const grow = Math.min(1, age/.35); const fade = age>duration-1 ? duration-age : 1;\n  ctx.save(); ctx.globalAlpha=Math.max(.15,fade)*.82;\n  for (let i=0;i<12;i++) {\n    const angle=i*Math.PI*2/12 + .22*Math.sin(age+i); const radius=(10+(i%4)*7)*grow;\n    const x=item.x+Math.cos(angle)*radius, y=item.y+Math.sin(angle)*radius;\n    ctx.fillStyle=i%3===0?\'#ffd166\':i%2?\'#ff7b3e\':\'#e84d2f\';\n    ctx.beginPath(); ctx.arc(x,y,(5+(i%3)*2)*grow,0,Math.PI*2); ctx.fill();\n  }\n  ctx.strokeStyle=\'rgba(255,123,62,.75)\';ctx.lineWidth=3;ctx.beginPath();ctx.arc(item.x,item.y,39*grow,0,Math.PI*2);ctx.stroke();ctx.restore();\n}\n\nfunction drawFlash(item, age) {\n  if (age > .7) return; const fade=1-age/.7, radius=16+age*72;\n  ctx.save(); ctx.globalAlpha=fade; ctx.strokeStyle=\'#fff4a8\'; ctx.fillStyle=\'rgba(255,255,225,.7)\';\n  ctx.beginPath();ctx.arc(item.x,item.y,12+age*18,0,Math.PI*2);ctx.fill();ctx.lineWidth=5;\n  for(let i=0;i<10;i++){const a=i*Math.PI/5;ctx.beginPath();ctx.moveTo(item.x+Math.cos(a)*18,item.y+Math.sin(a)*18);ctx.lineTo(item.x+Math.cos(a)*radius,item.y+Math.sin(a)*radius);ctx.stroke();}\n  ctx.restore();\n}\n\nfunction drawHe(item, age) {\n  if (age > .8) return; const fade=1-age/.8, radius=10+age*85;\n  ctx.save();ctx.globalAlpha=fade;ctx.fillStyle=\'rgba(255,174,72,.5)\';ctx.strokeStyle=\'#ffbd66\';ctx.lineWidth=5;\n  ctx.beginPath();ctx.arc(item.x,item.y,Math.min(25,radius),0,Math.PI*2);ctx.fill();\n  ctx.beginPath();ctx.arc(item.x,item.y,radius,0,Math.PI*2);ctx.stroke();ctx.restore();\n}\n\nfunction drawDecoy(item, age) {\n  if (age > 15) return; const pulse=14+(age%1)*20;\n  ctx.save();ctx.globalAlpha=.65*(1-age/15);ctx.strokeStyle=COLORS.decoy;ctx.lineWidth=4;\n  ctx.beginPath();ctx.arc(item.x,item.y,pulse,0,Math.PI*2);ctx.stroke();ctx.restore();\n}\n\nfunction drawUtility(item, time) {\n  if (time < item.t) return;\n  if (time < item.land) {\n    drawProjectile(item, time); return;\n  }\n  const age=time-item.land;\n  if (item.type===\'smoke\') drawSmoke(item,age);\n  else if (item.type===\'molotov\') drawFire(item,age);\n  else if (item.type===\'flash\') drawFlash(item,age);\n  else if (item.type===\'he\') drawHe(item,age);\n  else drawDecoy(item,age);\n}\n\nfunction roundClock(value) {\n  if (DATA.bombPlant !== null && value >= DATA.bombPlant) {\n    return {label:\'炸弹\', value:Math.max(0, DATA.bombClock-(value-DATA.bombPlant))};\n  }\n  return {label:\'回合\', value:Math.max(0, DATA.roundClock-value)};\n}\n\nfunction render() {\n  ctx.clearRect(0, 0, 1024, 1024);\n  ctx.fillStyle = \'#0d1118\'; ctx.fillRect(0, 0, 1024, 1024);\n  if (radar.complete && radar.naturalWidth) ctx.drawImage(radar, 0, 0, 1024, 1024);\n\n  for (const player of DATA.players) drawTrail(player, current);\n  drawSmokeLayer(current);\n  for (const item of DATA.utilities) {\n    if (item.type===\'smoke\') {\n      if (current>=item.t && current<item.land) drawProjectile(item,current);\n    } else drawUtility(item,current);\n  }\n  for (const item of DATA.kills) {\n    if (item.t > current) continue;\n    const size = item.first ? 13 : 10;\n    ctx.beginPath(); ctx.moveTo(item.x-size,item.y-size); ctx.lineTo(item.x+size,item.y+size);\n    ctx.moveTo(item.x+size,item.y-size); ctx.lineTo(item.x-size,item.y+size);\n    ctx.strokeStyle = COLORS.kill; ctx.lineWidth = 5; ctx.stroke();\n  }\n  for (const player of DATA.players) {\n    const p = sample(player.path, current); if (!p) continue;\n    ctx.beginPath(); ctx.arc(p.x, p.y, 11, 0, Math.PI * 2);\n    ctx.fillStyle = COLORS[player.side]; ctx.fill();\n    ctx.strokeStyle = \'#080b0f\'; ctx.lineWidth = 3; ctx.stroke();\n    if (DATA.labels) {\n      ctx.font = \'700 15px Inter, Microsoft YaHei, sans-serif\';\n      ctx.textAlign = \'center\'; ctx.lineWidth = 4; ctx.strokeStyle = \'#080b0f\';\n      ctx.strokeText(player.name, p.x, p.y - 16); ctx.fillStyle = \'#f2f5f8\'; ctx.fillText(player.name, p.x, p.y - 16);\n    }\n  }\n  timeline.value = current.toFixed(2);\n  const progress = current / Math.max(.01, DATA.maximum) * 100;\n  timeline.style.background = `linear-gradient(to right,#4da3ff 0%,#4da3ff ${progress}%,#293040 ${progress}%,#293040 100%)`;\n  elapsed.textContent = formatVideoTime(current);\n  const liveClock = roundClock(current);\n  clock.textContent = \'比赛时钟 · \' + liveClock.label + \' \' + formatTime(liveClock.value, true);\n  badge.textContent = \'R\' + String(DATA.round).padStart(2,\'0\') + \' · 已进行 \' + formatTime(current, true);\n  hudRender(current);\n}\n\nfunction stop() {\n  playing = false; previousStamp = null; toggle.textContent = \'▶ 播放\';\n  if (raf) cancelAnimationFrame(raf); raf = null;\n}\n\nfunction loop(stamp) {\n  if (!playing) return;\n  if (previousStamp === null) previousStamp = stamp;\n  const delta = Math.min((stamp - previousStamp) / 1000, 0.1);\n  previousStamp = stamp; current += delta * speed;\n  if (current >= DATA.maximum) { current = DATA.maximum; render(); stop(); return; }\n  render(); raf = requestAnimationFrame(loop);\n}\n\nfunction togglePlayback() {\n  if (playing) { stop(); return; }\n  if (current >= DATA.maximum) current = 0;\n  playing = true; previousStamp = null; toggle.textContent = \'Ⅱ 暂停\';\n  raf = requestAnimationFrame(loop);\n}\n\ntoggle.addEventListener(\'click\', togglePlayback);\ntimeline.addEventListener(\'input\', () => { current = Number(timeline.value); previousStamp = null; render(); });\ndocument.querySelectorAll(\'[data-speed]\').forEach(button => button.addEventListener(\'click\', () => {\n  speed = Number(button.dataset.speed);\n  document.querySelectorAll(\'[data-speed]\').forEach(item => item.classList.toggle(\'active\', item === button));\n}));\ndocument.addEventListener(\'keydown\', event => { if (event.code === \'Space\') { event.preventDefault(); togglePlayback(); } });\nradar.onload = render;\ntotal.textContent = formatVideoTime(DATA.maximum);\nbuildMarkers();\nrender();\n</script>\n</body>\n</html>\n')
    return (
        template.replace("__PAYLOAD__", payload_json)
        .replace("__RADAR__", radar_uri(str(load_match(bundle_path).map_name)))
        .replace("__ROUND__", f"{round_num:02d}")
        .replace("__MAX__", f"{float(payload['maximum']):.3f}")
        .replace("__START__", f"{start:.3f}")
    )


def event_rows(
    data, round_num: int, second: float, *, include_utility: bool = False
) -> list[dict[str, object]]:
    events: list[dict[str, object]] = []

    # ── Kill events ──
    for row in round_kills(data, round_num, second).itertuples():
        weapon_raw = str(getattr(row, "weapon", ""))
        weapon_display = weapon_name(weapon_raw)
        events.append(
            {
                "seconds": float(row.seconds),
                "kind": "kill",
                "body": t('<b>{}</b> 击杀 {} · {}', html.escape(str(row.attacker)), html.escape(str(row.victim)), html.escape(weapon_display)),
            }
        )

    # ── Bomb events (plant / defuse / detonate) ──
    if not data.bomb_events.empty:
        bomb_round = data.bomb_events.loc[data.bomb_events["round"] == round_num]
        for _, row in bomb_round.iterrows():
            if float(row.seconds) > second:
                continue
            parts: list[str] = []
            player = row.get("player", "")
            team = row.get("team", "")
            bombsite = row.get("bombsite", "")
            if pd.notna(player) and str(player).strip():
                parts.append(f"<b>{html.escape(str(player))}</b>")
            if pd.notna(team) and str(team).strip():
                parts.append(f"（{html.escape(str(team))}）")
            ev = str(row.event).lower()
            if "plant" in ev:
                action = t('下包')
            elif "defuse" in ev:
                action = t('拆包')
            elif "detonate" in ev or "explode" in ev:
                action = t('炸弹爆炸')
            elif ev == "drop":
                action = t('丢下 C4')
            elif ev == "pickup":
                action = t('捡起 C4')
            else:
                action = html.escape(str(row.event))
            parts.append(action)
            if pd.notna(bombsite) and str(bombsite).strip():
                parts.append(f"· {html.escape(str(bombsite))}")
            events.append(
                {
                    "seconds": float(row.seconds),
                    "kind": "bomb",
                    "body": " ".join(parts),
                }
            )

    # ── Evidence-backed smoke landing annotations (always shown when landed) ──
    annotations = _get_smoke_annotations(data)
    smoke_ids_this_round: set[int] = set()
    if not annotations.empty:
        round_named = annotations.loc[
            (annotations["round"] == round_num) & (annotations["is_named"])
        ]
        for _, ann in round_named.iterrows():
            if float(ann.land_seconds) > second:
                continue
            gid = int(ann.grenade_id)
            events.append(
                {
                    "seconds": float(ann.land_seconds),
                    "kind": "smoke",
                    "body": t('<b>{}</b> 投出 {}', html.escape(str(ann.thrower)), html.escape(str(ann.display_name))),
                }
            )
            smoke_ids_this_round.add(gid)

    # ── Utility events (optional; skip named smokes to avoid duplicate rows) ──
    if include_utility:
        for idx, row in round_utility(data, round_num, second).iterrows():
            if idx in smoke_ids_this_round:
                continue
            events.append(
                {
                    "seconds": float(row.seconds),
                    "kind": "utility",
                    "body": t('<b>{}</b> 投出{}', html.escape(str(row.thrower)), html.escape(str(row.utility_label))),
                }
            )

    return sorted(events, key=lambda item: float(item["seconds"]), reverse=True)


def event_panel(
    data,
    round_num: int,
    second: float,
    *,
    overview: bool = False,
    include_utility: bool = False,
) -> None:
    row = data.rounds.loc[data.rounds["round"] == round_num].iloc[0]
    score_a, score_b = score_after_round(data, round_num)
    events = event_rows(
        data, round_num, second, include_utility=include_utility
    )
    has_named_smokes = any(e.get("kind") == "smoke" for e in events)
    if not events:
        event_html = (
            t('<div class="empty-event">该时刻前无击杀或炸弹事件。</div>')
            if not include_utility and not has_named_smokes
            else t('<div class="empty-event">该时刻前无事件。</div>')
        )
    else:
        event_html_lines = []
        for i, event in enumerate(events):
            line = (
                f'<div class="event {event["kind"]}">'
                f'<div class="event-time">{fmt_time(float(event["seconds"]))}</div>'
                f'<div class="event-track">'
                f'<div class="event-dot"></div>'
                f'{"<div class=\"event-line\"></div>" if i < len(events) - 1 else ""}'
                f'</div>'
                f'<div class="event-body">{event["body"]}</div>'
                f"</div>"
            )
            event_html_lines.append(line)
        event_html = "".join(event_html_lines)
    # Build feed label
    if include_utility:
        feed_status = t('含全部道具事件')
    elif has_named_smokes:
        feed_status = t('含关键落点烟雾')
    else:
        feed_status = t('普通道具已隐藏')
    feed_title = (
        t('EVENT FEED · 本回合事件总览')
        if overview
        else t('EVENT FEED · 截至 {}', fmt_time(second))
    )
    smoke_disclaimer = (
        t('<div class="smoke-disclaimer">烟雾起点与落点按实际坐标识别；社区烟名需结合完整轨迹，不代表投掷目的</div>')
        if has_named_smokes
        else ""
    )
    panel = t('\n        <div class="round-panel">\n          <div class="round-header">\n            <div>\n              <div class="round-no">ROUND {}</div>\n              <div class="winner">{} 获胜</div>\n            </div>\n            <div class="running-score">{} : {}</div>\n          </div>\n          <div class="event-feed-label">{} · {}</div>\n          {}\n          <div class="event-feed">{}</div>\n        </div>\n    ', format(round_num, '02d'), html.escape(str(row.winner)), score_a, score_b, feed_title, feed_status, smoke_disclaimer, event_html)
    st.markdown(panel, unsafe_allow_html=True)


def round_rail(data, active_round: int) -> None:
    chips = []
    for row in data.rounds.itertuples():
        winner_side = str(row.winning_side).lower()
        side_class = "t" if winner_side == "t" else "ct"
        active = " active" if row.round == active_round else ""
        chips.append(
            t('<div class="round-chip {}{}" title="R{} · {} · {} 方获胜">{}</div>', side_class, active, row.round, html.escape(str(row.winner)), winner_side.upper(), row.round)
        )
    st.markdown(
        '<div class="round-rail">' + "".join(chips) + "</div>",
        unsafe_allow_html=True,
    )


def position_snapshot_map(
    data, team: str, side: str, second: int, *, height: int = 600
) -> go.Figure:
    rows = project_frame(control_snapshot(data, team, side, second), data.map_name)
    fig = radar_base(data.map_name, height=height)
    if rows.empty:
        return fig
    color = T_COLOR if side == "T" else CT_COLOR
    rows["zone"] = rows["area"].map(AREA_GROUP).fillna("OTHER")
    summary = rows.groupby("zone", as_index=False).agg(
        radar_x=("radar_x", "median"),
        radar_y=("radar_y", "median"),
        observations=("player", "size"),
        rounds=("round", "nunique"),
    )
    dominant_areas = (
        rows.groupby("zone")["area"]
        .agg(lambda values: values.value_counts().index[0])
        .rename("dominant_area")
        .reset_index()
    )
    summary = summary.merge(dominant_areas, on="zone", validate="one_to_one")
    summary["share"] = summary["observations"] / summary["observations"].sum()
    summary["group_label"] = summary["zone"].map(ZONE_LABEL).map(label)
    summary["area_label"] = summary["dominant_area"].map(
        lambda value: label(AREA_LABEL.get(str(value), str(value)))
    )
    summary["zone_label"] = summary.apply(
        lambda row: row.area_label if row.zone == "OTHER" else row.group_label,
        axis=1,
    )
    summary["display_label"] = summary.apply(
        lambda row: f"{row.zone_label} {row.share:.0%}", axis=1
    )

    # One aggregate footprint per tactical zone replaces dozens of unrelated
    # player/round dots. The halo and core both scale with observation share.
    fig.add_trace(
        go.Scatter(
            x=summary.radar_x,
            y=summary.radar_y,
            mode="markers",
            marker=dict(
                size=summary["share"].mul(105).add(34),
                color=color,
                opacity=0.13,
                line=dict(width=0),
            ),
            hoverinfo="skip",
            showlegend=False,
        )
    )
    fig.add_trace(
        go.Scatter(
            x=summary.radar_x,
            y=summary.radar_y,
            mode="markers+text",
            text=summary["display_label"],
            customdata=summary[["zone_label", "group_label", "area_label", "observations", "rounds", "share"]].to_numpy(),
            marker=dict(
                size=summary["share"].mul(34).add(12),
                color=color,
                opacity=0.82,
                line=dict(width=2, color="#080b0f"),
            ),
            textposition="top center",
            textfont=dict(color="#e8edf4", size=11, family="Inter, sans-serif"),
            hovertemplate=(
                t('<b>%{customdata[0]}</b><br>战术分组：%{customdata[1]}<br>主要细分位置：%{customdata[2]}<br>位置观测：%{customdata[3]}<br>覆盖回合：%{customdata[4]}<br>占比：%{customdata[5]:.0%}<extra></extra>')
            ),
            showlegend=False,
        )
    )
    return fig


def route_matrix_figure(
    data,
    team: str,
    side: str,
    checkpoints: tuple[float, ...] = (20.0, 40.0, 60.0),
) -> go.Figure:
    """Compact round-by-round route comparison without plotting player dots."""
    routes = round_routes(data, team, side, checkpoints)
    rounds = routes["round"].drop_duplicates().astype(int).tolist()
    if not rounds:
        return go.Figure()

    state_code = {
        "MISSING": 0,
        "A": 1,
        "B": 2,
        "MID": 3,
        "MIXED": 4,
        "OTHER": 5,
        "WIN": 6,
        "LOSS": 7,
    }
    state_text = {
        "MISSING": "—",
        "A": "A",
        "B": "B",
        "MID": t('中'),
        "MIXED": t('散'),
        "OTHER": "匪" if side == "T" else "警",
        "WIN": t('胜'),
        "LOSS": t('负'),
    }
    colors = [
        "#171e28",  # round already ended
        "#b86438",  # A emphasis: orange, separate from loss red
        "#168c83",  # B emphasis: teal, separate from win green
        "#465f9d",  # mid emphasis
        "#626978",  # split shape
        "#363d48",  # back/other
        "#2e673d",  # round won
        "#6b2937",  # round lost
    ]
    color_scale: list[list[object]] = []
    for index, color in enumerate(colors):
        color_scale.extend(
            [[index / len(colors), color], [(index + 1) / len(colors), color]]
        )

    matrix: list[list[int]] = []
    labels: list[list[str]] = []
    hover_rows: list[list[str]] = []
    for round_num in rounds:
        round_rows = routes.loc[routes["round"] == round_num].set_index("seconds")
        z_row: list[int] = []
        text_row: list[str] = []
        hover_row: list[str] = []
        for checkpoint in checkpoints:
            item = round_rows.loc[float(checkpoint)]
            if bool(item["available"]):
                state = str(item["dominant_zone"])
                hover = (
                    t('<b>R{} · {}</b><br>A 区 {} · B 区 {} · 中路 {} · {} {}<br>存活位置观测 {}', format(round_num, '02d'), fmt_time(float(checkpoint)), int(item['A']), int(item['B']), int(item['MID']), '匪家' if side == 'T' else '警家', int(item['OTHER']), int(item['A'] + item['B'] + item['MID'] + item['OTHER']))
                )
            else:
                state = "MISSING"
                hover = t('<b>R{} · {}</b><br>此前回合已经结束', format(round_num, '02d'), fmt_time(float(checkpoint)))
            z_row.append(state_code[state])
            text_row.append(state_text[state])
            hover_row.append(hover)

        won_round = bool(round_rows["won_round"].iloc[0])
        outcome = "WIN" if won_round else "LOSS"
        z_row.append(state_code[outcome])
        text_row.append(state_text[outcome])
        hover_row.append(
            t('<b>R{}</b><br>{} {}本回合', format(round_num, '02d'), team, '赢下' if won_round else '输掉')
        )
        matrix.append(z_row)
        labels.append(text_row)
        hover_rows.append(hover_row)

    x_labels = [fmt_time(second) for second in checkpoints] + ["结果"]
    figure = go.Figure(
        go.Heatmap(
            z=matrix,
            x=x_labels,
            y=[f"R{round_num:02d}" for round_num in rounds],
            text=labels,
            customdata=hover_rows,
            texttemplate="%{text}",
            textfont=dict(color="#f3f6fa", size=14, family="Inter, sans-serif"),
            hovertemplate="%{customdata}<extra></extra>",
            colorscale=color_scale,
            zmin=-0.5,
            zmax=len(colors) - 0.5,
            showscale=False,
            xgap=6,
            ygap=6,
        )
    )
    figure.update_layout(
        height=max(340, len(rounds) * 44 + 100),
        margin=dict(l=12, r=12, t=12, b=12),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color="#dfe7f1", family="Inter, sans-serif"),
        hoverlabel=dict(bgcolor="#101722", bordercolor="#2a3443", font_color="#eef3f8"),
        xaxis=dict(side="top", fixedrange=True, tickfont=dict(size=12), showgrid=False),
        yaxis=dict(autorange="reversed", fixedrange=True, tickfont=dict(size=12), showgrid=False),
    )
    return figure


# ════════════════════════════════════════════════════════════════════
# PAGE LAYOUT
# ════════════════════════════════════════════════════════════════════

_LEGACY_SCREEN_ALIASES = {
    "跨队比较": "研究工作台",
    "证据回放": "回放",
    "回合复盘": "回放",
    "战术模式": "单场工具",
    "复盘报告": "单场工具",
    "多场样本": "单场工具",
}

# ── 界面语言 / interface language ──
# Decided once per script run, before anything renders.  Navigation values stay
# Chinese because they are compared with == throughout; only their visible
# labels change.
#
# Every formatter below is built *from the current run*, never as a closure that
# reads the language later: Streamlit re-evaluates format_func outside the script
# thread when it resolves a widget's index, and the context variable there still
# holds the default.  Capturing the resolved strings now keeps each widget's
# option list stable for the whole run.
set_language(st.session_state.get("ui_language"))

# Switching language invalidates every widget whose *stored value* is a key into
# a language-dependent label table.  Streamlit keeps the selection per widget
# key, and a value chosen in the previous language would then be rendered by the
# new language's formatter — which is why these three selectboxes showed中文 after
# a switch even though their option lists were already English.  They are reset
# to their own defaults; the loaded match, round and page are untouched.
_previous_language = st.session_state.get("_rendered_language")
if _previous_language is not None and _previous_language != get_language():
    for _stale_key in (
        "research_team_a",
        "research_team_b",
        "replay_profile_sel",
        "replay_match_sel",
        "series_profile_sel",
        "v3_economy_T",
        "v3_economy_CT",
        "v3_evidence_team_T",
        "v3_evidence_team_CT",
        "v3_evidence_formation_T",
        "v3_evidence_formation_CT",
        "series_match_filter_T",
        "series_match_filter_CT",
        "series_formation_filter_T",
        "series_formation_filter_CT",
    ):
        st.session_state.pop(_stale_key, None)
st.session_state["_rendered_language"] = get_language()

_SCREEN_LABEL = {
    "研究工作台": "Research",
    "回放": "Replay",
    "单场工具": "Tools",
}
_TOOL_LABEL = {
    "战术模式": "Tactics",
    "复盘报告": "Debrief",
    "多场样本": "Samples",
}

screen_label = label_formatter(_SCREEN_LABEL if is_english() else None)


def _build_formation_option():
    """Renderer for structure filter options, with the language fixed now.

    The sentinel stays the raw Chinese key so the comparisons further down keep
    working; only its rendering changes.  Built once per run for the same reason
    as every other formatter here: Streamlit re-evaluates format_func outside the
    script thread, where the active language is back to its default.
    """
    all_structures = t('全部结构')
    english = is_english()

    def render(value: str) -> str:
        if value == "全部结构":
            return all_structures
        # ``english`` is passed explicitly: this renderer is called again outside
        # the script thread, where the active language is back to its default.
        return formation(value, english=english)

    return render


_formation_option = _build_formation_option()

tool_label = label_formatter(_TOOL_LABEL if is_english() else None)
utility_formatter = label_formatter(
    {value: label(value) for value in UTILITY_LABELS} if is_english() else None
)
ECONOMY_FILTER_LABELS = {value: label(value) for value in ECONOMY_FILTER_OPTIONS}


def _economy_options() -> list[str]:
    """Economy filter options as rendered labels.

    The labels themselves are the option values so a language switch can never
    leave a stale selection on screen; ``_ECONOMY_FROM_LABEL`` maps them back.
    """
    return [ECONOMY_FILTER_LABELS.get(value, value) for value in ECONOMY_FILTER_OPTIONS]


#: Rendered economy label → internal class name, in the active language.
_ECONOMY_FROM_LABEL = {
    ECONOMY_FILTER_LABELS.get(value, value): value for value in ECONOMY_FILTER_OPTIONS
}

def _match_formatter(labels: dict[str, str]) -> object:
    """Series-page match labels; the "all matches" sentinel is translated."""
    all_matches = t('全部比赛')
    return lambda value: all_matches if value == "全部比赛" else labels.get(value, str(value))


pending_screen = st.session_state.pop("_pending_screen", None)
if pending_screen:
    st.session_state["screen"] = _LEGACY_SCREEN_ALIASES.get(pending_screen, pending_screen)

current_nav = _LEGACY_SCREEN_ALIASES.get(
    st.session_state.get("screen", "研究工作台"),
    st.session_state.get("screen", "研究工作台"),
)
if current_nav != st.session_state.get("screen"):
    st.session_state["screen"] = current_nav

is_workspace = current_nav == "研究工作台"
is_replay_view = current_nav == "回放"
is_tool_view = current_nav == "单场工具"

# ── 数据来源：仅两种来源，没有默认比赛 ──
evidence_bundle = st.session_state.get("active_replay_bundle")
manual_bundle = st.session_state.get("manual_replay_bundle")
replay_source = evidence_bundle or (manual_bundle if is_replay_view else None)
tool_source = manual_bundle if is_tool_view else None
data = None
data_loaded = False
if is_replay_view and replay_source:
    data = load_match(str(replay_source))
    data_loaded = True
elif is_tool_view and tool_source:
    data = load_match(str(tool_source))
    data_loaded = True

# ════════════════════════════════════════════════════════════════════
# 只在 data 加载后计算比分/胜者
# ════════════════════════════════════════════════════════════════════
if data_loaded:
    final_round = data.rounds.iloc[-1]
    score_a, score_b = int(final_round.team_a_score), int(final_round.team_b_score)
    winner = data.team_a if score_a > score_b else data.team_b

# Resolve the initial workspace scope before rendering the sidebar.  Without
# this pass the sidebar shows "? · 未选择 vs 未选择" while the main view has
# already selected its default Mirage/Falcons/Spirit comparison.
if is_workspace:
    _workspace_profiles = list(available_research_profiles())
    _workspace_maps = sorted(
        map_name
        for map_name in {str(profile["map"]) for profile in _workspace_profiles}
        if len({
            _research_team_key(profile["team"])
            for profile in _workspace_profiles
            if profile["map"] == map_name
        }) >= 2
    )
    if _workspace_maps:
        _workspace_default_map = (
            "de_mirage" if "de_mirage" in _workspace_maps else _workspace_maps[0]
        )
        if st.session_state.get("research_map") not in _workspace_maps:
            st.session_state["research_map"] = _workspace_default_map
        _workspace_map_profiles = [
            profile
            for profile in _workspace_profiles
            if profile["map"] == st.session_state["research_map"]
        ]
        _workspace_profile_ids = [
            str(profile["id"]) for profile in _workspace_map_profiles
        ]
        _workspace_default_a = next(
            (
                str(profile["id"])
                for profile in _workspace_map_profiles
                if _research_team_key(profile["team"]) == "falcons"
            ),
            _workspace_profile_ids[0],
        )
        if st.session_state.get("research_team_a") not in _workspace_profile_ids:
            st.session_state["research_team_a"] = _workspace_default_a
        _workspace_selected_a = next(
            profile
            for profile in _workspace_map_profiles
            if str(profile["id"]) == str(st.session_state["research_team_a"])
        )
        _workspace_candidates_b = [
            profile
            for profile in _workspace_map_profiles
            if _research_team_key(profile["team"])
            != _research_team_key(_workspace_selected_a["team"])
        ]
        if _workspace_candidates_b:
            _workspace_candidate_b_ids = [
                str(profile["id"]) for profile in _workspace_candidates_b
            ]
            _workspace_default_b = next(
                (
                    str(profile["id"])
                    for profile in _workspace_candidates_b
                    if _research_team_key(profile["team"]) == "spirit"
                ),
                _workspace_candidate_b_ids[0],
            )
            if st.session_state.get("research_team_b") not in _workspace_candidate_b_ids:
                st.session_state["research_team_b"] = _workspace_default_b

# ── 侧边栏 ──
with st.sidebar:
    st.markdown(
        '<div class="sidebar-brand">CS TACTICAL LENS</div>',
        unsafe_allow_html=True,
    )
    # The switch only writes session state; the value is applied by
    # set_language() at the top of the next run, so a page is never half
    # rendered in two languages.
    st.segmented_control(
        "界面语言 / Language",
        list(LANGUAGES),
        default=normalize_language(st.session_state.get("ui_language")),
        format_func=lambda code: LANGUAGE_LABELS[code],
        key="ui_language",
        label_visibility="collapsed",
    )
    st.divider()
    if is_workspace:
        st.markdown(t('### 研究工作台'))
        _profile_names = {
            str(profile["id"]): str(profile["team"])
            for profile in available_research_profiles()
        }
        _sid_a = _profile_names.get(str(st.session_state.get("research_team_a", "")), "未选择")
        _sid_b = _profile_names.get(str(st.session_state.get("research_team_b", "")), "未选择")
        st.caption(t('当前范围：{} · {} vs {}', st.session_state.get('research_map', '?').replace('de_', '').title(), _sid_a, _sid_b))
        st.divider()
        st.caption(t('同图接触前结构 · 可回到具体回合复核'))
        st.divider()
        st.caption(
            t('队伍、地图与阵容期只从本地已验证的 series 中出现；具体回合证据可载入本地回放。')
        )
    elif is_replay_view:
        if evidence_bundle and data_loaded:
            st.markdown(t('### 研究证据回放'))
            st.caption(
                f"{data.team_a} vs {data.team_b} · "
                f"{data.map_name.replace('de_', '').upper()}"
            )
            st.divider()
            st.success(t('当前为跨队证据回放'))
            st.caption(t('此页面只用于复核已选中的具体比较证据回合。'))
        elif manual_bundle and data_loaded:
            # Detect showcase bundle
            is_showcase = str(manual_bundle) == str(SHOWCASE_BUNDLE_DIR) if SHOWCASE_BUNDLE_DIR else False
            if is_showcase:
                st.markdown(t('### 公开 Showcase'))
                st.caption(f"{data.team_a} vs {data.team_b} · {data.map_name.replace('de_','').upper()}")
                st.divider()
                st.success(t('📦 公开演示 · 8 Hz 轻量轨迹'))
                st.caption(
                    t('这是一个真实比赛的全事件轻量还原，用于快速体验回放交互。完整本地 V4 保留更高时基的轨迹；此演示不进入跨队研究结论。')
                )
            else:
                st.markdown(t('### 手动回放'))
                st.caption(f"{data.team_a} vs {data.team_b} · {data.map_name.replace('de_','').upper()}")
                st.divider()
                st.success(t('手动选择'))
                st.caption(t('选择比赛来源：研究工作台 profile → manifest 中的比赛。'))
        else:
            st.markdown(t('### 回放'))
            st.caption(t('请先选择一个已验证比赛'))
            st.divider()
            st.caption(t('从研究工作台选证据行进入，或在本页手动选择比赛。'))
        st.divider()
        if data_loaded:
            st.caption(
                t('地图坐标、击杀、选手轨迹和道具落点均来自绑定的 Demo。')
            )
    else:
        st.markdown(t('### 单场工具'))
        st.caption(t('战术模式 · 复盘报告 · 多场样本'))
        st.divider()
        st.caption(t('这些是单场/单队辅助工具，不构成跨队比较结论。'))
        st.divider()
        if data_loaded:
            st.caption(
                t('地图坐标、击杀、选手轨迹和道具落点均来自本场 demo，不推及战队长期习惯。')
            )

# ── 头部 / 比分 ──

st.markdown(
    t('\n    <div class="product-rail">\n      <span><span class="rail-index">CTL</span>&nbsp;&nbsp; 反恐精英战术分析</span>\n      <span class="rail-status">本地语料已载入</span>\n    </div>\n    '),
    unsafe_allow_html=True,
)

# ── 头部 / 比分 ──
if is_workspace:
    st.markdown(
        t('<div class="kicker"><span class="dot"></span>研究工作台 · 已验证系列</div>'),
        unsafe_allow_html=True,
    )
    st.title("CS Tactical Lens")
    st.caption(t('从同图多场样本中筛选可复核的开局结构，再回到具体 Demo 证据核对。'))
elif is_replay_view:
    if evidence_bundle and data_loaded:
        st.markdown(
            t('<div class="kicker"><span class="dot"></span>证据回放 · 跨队样本</div>'),
            unsafe_allow_html=True,
        )
        st.title("CS Tactical Lens")
        st.caption(
            t('当前页面：{} vs {} · {} · 比较证据回放', data.team_a, data.team_b, data.map_name.replace('de_', '').upper())
        )
    elif manual_bundle and data_loaded:
        st.markdown(
            t('<div class="kicker"><span class="dot"></span>手动回放 · 当前对局</div>'),
            unsafe_allow_html=True,
        )
        st.title("CS Tactical Lens")
        st.caption(t('当前页面：{} vs {} · {} · 手动回合回放', data.team_a, data.team_b, data.map_name.replace('de_', '').upper()))
    else:
        st.markdown(
            '<div class="kicker"><span class="dot"></span>REPLAY</div>',
            unsafe_allow_html=True,
        )
        st.title("CS Tactical Lens")
        st.caption(t('请先选择一个已验证比赛开始回放。'))
    if data_loaded:
        st.markdown(
            f"""
        <div class="scoreboard">
          <div class="team-block">
            <div class="team-info">
              <div class="team-label">{t('胜者') if winner == data.team_a else ''} TEAM A</div>
              <div class="team-name">{html.escape(data.team_a.upper())}</div>
            </div>
            <div class="team-score-num t">{score_a}</div>
          </div>
          <div class="match-badge">
            <div class="map-name">{html.escape(data.map_name.replace('de_', '').upper())}</div>
            <div class="match-meta">PRO MATCH · MAP 1 · {len(data.rounds)} ROUNDS</div>
          </div>
          <div class="team-block right">
            <div class="team-score-num ct">{score_b}</div>
            <div class="team-info">
              <div class="team-label">{t('胜者') if winner == data.team_b else ''} TEAM B</div>
              <div class="team-name">{html.escape(data.team_b.upper())}</div>
            </div>
          </div>
        </div>
        """,
            unsafe_allow_html=True,
        )

screen = st.radio(
    t('页面'), ["研究工作台", "回放", "单场工具"], horizontal=True,
    format_func=screen_label,
    label_visibility="collapsed", key="screen"
)

tool = ""
if screen == "单场工具":
    st.markdown(
        t('<div class="section-label">单场 / 单队辅助分析</div>'),
        unsafe_allow_html=True,
    )
    st.caption(t('这些是单场/单队辅助工具，不构成跨队比较结论。'))
    tool = st.radio(
        t('工具'), ["战术模式", "复盘报告", "多场样本"], horizontal=True,
        format_func=tool_label,
        key="single_match_tool",
    )

# ════════════════════════════════════════════════════════════════════
# 页面 1 — 回合复盘
# ════════════════════════════════════════════════════════════════════
if screen == "回放":
    if data_loaded and st.button(t('更换比赛'), key="change_replay_source"):
        st.session_state.pop("active_replay_bundle", None)
        st.session_state.pop("manual_replay_bundle", None)
        st.rerun()
    if evidence_bundle:
        replay_event = str(data.metadata.get("event", "跨队证据"))
        replay_date = str(data.metadata.get("date", "")).strip()
        st.info(
            t('当前回放来自研究工作台证据：{} vs {} · {}{}。默认单场 Demo 与比较证据 bundle 是两个独立来源；当前页面只用于复核这条已选证据。', data.team_a, data.team_b, replay_event, f' · {replay_date}' if replay_date else '')
        )
    elif manual_bundle and data_loaded:
        st.info(
            t('当前回放手动选择：{} vs {} · {}。', data.team_a, data.team_b, data.map_name.replace('de_', '').upper())
        )
    else:
        st.info(t("请先进入'研究工作台'从证据行进入，或在本页手动选择比赛开始回放。"))

        # ── Showcase bundle card (public demo without full corpus) ──
        if SHOWCASE_BUNDLE_DIR.is_dir() and (SHOWCASE_BUNDLE_DIR / "metadata.json").is_file():
            try:
                showcase_meta = json.loads((SHOWCASE_BUNDLE_DIR / "metadata.json").read_text(encoding="utf-8"))
                if showcase_meta.get("showcase") and (SHOWCASE_BUNDLE_DIR / "positions.csv.gz").is_file():
                    s_team_a = str(showcase_meta.get("team_a", "?"))
                    s_team_b = str(showcase_meta.get("team_b", "?"))
                    s_map = str(showcase_meta.get("map_name", "?")).replace("de_", "").upper()
                    with st.container(border=True):
                        st.markdown(t('**📦 公开 Showcase**'))
                        st.caption(
                            t('{} vs {} · {} · 8 Hz 轨迹轻量演示', s_team_a, s_team_b, s_map)
                        )
                        if st.button(
                            t('加载公开 Showcase · {} vs {} · {}', s_team_a, s_team_b, s_map),
                            key="load_showcase_replay",
                        ):
                            st.session_state.pop("active_replay_bundle", None)
                            st.session_state["manual_replay_bundle"] = str(SHOWCASE_BUNDLE_DIR)
                            st.rerun()
                    st.divider()
            except (json.JSONDecodeError, OSError):
                pass

        profiles = list(available_research_profiles())
        if profiles:
            profile_ids = sorted({str(p["id"]) for p in profiles})
            sel_profile_id = st.selectbox(
                t('选择队伍 series'),
                profile_ids,
                format_func=bilingual_formatter(lambda: {
                    str(p["id"]): f"{p['team']} · {p['season']} · {p['map'].replace('de_','').title()}"
                    for p in profiles
                }),
                key="replay_profile_sel",
            )
            sel_profile = next(p for p in profiles if p["id"] == sel_profile_id)
            manifest_path = Path(sel_profile["manifest"])
            if manifest_path.is_file():
                try:
                    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
                    match_list = manifest.get("matches", [])
                    if match_list:
                        # Only show matches whose bundle actually exists locally
                        match_ids = []
                        for m in match_list:
                            bv = str(m.get("bundle", ""))
                            if not bv:
                                continue
                            bp = Path(bv)
                            if not bp.is_absolute():
                                bp = (manifest_path.parent / bp).resolve()
                            if bp.is_dir():
                                match_ids.append(str(m["id"]))
                        if not match_ids:
                            st.caption(t('此 series 的比赛数据不包含在当前设备中。'))
                        else:
                            sel_match_id = st.selectbox(
                                t('选择比赛'),
                                match_ids,
                                format_func=bilingual_formatter(lambda: {
                                    str(m["id"]): f"{m.get('event','?')} vs {m.get('opponent','?')} "
                                    f"({m.get('date','?')})"
                                    for m in match_list
                                }),
                                key="replay_match_sel",
                            )
                            sel_match = next(m for m in match_list if str(m["id"]) == sel_match_id)
                            bundle_value = str(sel_match.get("bundle", ""))
                            if bundle_value:
                                bundle_path = Path(bundle_value)
                                if not bundle_path.is_absolute():
                                    bundle_path = (manifest_path.parent / bundle_path).resolve()
                                if bundle_path.is_dir() and st.button(t('加载回放'), key="load_manual_replay"):
                                    st.session_state.pop("active_replay_bundle", None)
                                    st.session_state["manual_replay_bundle"] = str(bundle_path)
                                    st.rerun()
                except (json.JSONDecodeError, KeyError, TypeError):
                    st.warning(t('无法读取比赛 manifest。'))
        st.stop()

    if data_loaded and (evidence_bundle or manual_bundle):
        st.markdown(
            t('<div class="section-label">回合回放 · 把结论放回小地图与时间轴</div>'),
            unsafe_allow_html=True,
        )
    control_a, control_b, control_c, control_d = st.columns([0.8, 1.25, 1.35, 0.7])
    with control_a:
        selected_round = st.selectbox(
            t('回合'),
            data.rounds["round"].tolist(),
            format_func=lambda value: f"R{value:02d}",
            key="selected_round",
        )
    round_positions = data.positions.loc[data.positions["round"] == selected_round]
    event_frames = [
        data.kills.loc[data.kills["round"] == selected_round, ["seconds"]],
        data.grenades.loc[data.grenades["round"] == selected_round, ["seconds"]],
    ]
    if not data.bomb_events.empty:
        event_frames.append(
            data.bomb_events.loc[data.bomb_events["round"] == selected_round, ["seconds"]]
        )
    round_events = pd.concat(event_frames)
    maximum_second = max(
        10,
        int(math.ceil(max(round_positions.seconds.max(), round_events.seconds.max()))),
    )
    time_key = f"time_r{selected_round}"
    if time_key not in st.session_state:
        st.session_state[time_key] = 0
    selected_second = int(st.session_state[time_key])
    with control_b:
        playback_mode = st.toggle(t('连续播放'), value=True, key="playback_mode")
        if playback_mode:
            st.caption(t('在小地图下方播放、暂停或拖动时间轴'))
        else:
            selected_second = st.slider(
                t('已进行时间（真实秒）'),
                0,
                maximum_second,
                step=1,
                key=time_key,
            )
    with control_c:
        layer_options = [t('击杀位置'), t('道具落点')] if playback_mode else [t('移动轨迹'), t('击杀位置'), t('道具落点')]
        default_layers = [layer for layer in layer_options if layer != "道具落点"]
        layers = st.multiselect(
            t('战术图层'),
            layer_options,
            default=default_layers,
        )
    with control_d:
        show_labels = st.toggle(t('选手名'), value=True)
        show_utility_events = st.toggle(
            t('显示全部普通道具事件'),
            value=False,
            help=t('长枪局的常规烟、闪、雷默认隐藏；打开后可查看完整投掷事件。'),
        )

    if playback_mode:
        # The OB-style loadout panels need the full content width.  Keeping the
        # event feed beside the iframe squeezed it below the 980px breakpoint,
        # which stacked T/CT cards above and below the radar instead of using
        # the radar's empty flanks.
        st.iframe(
            round_playback_html(
                selected_round,
                tuple(layers),
                show_labels,
                selected_second,
                str(replay_source),
                include_loadout=True,
            ),
            height=780,
            width="stretch",
        )
        with st.expander(t('本回合完整事件列表（可选）'), expanded=False):
            event_panel(
                data,
                selected_round,
                maximum_second,
                overview=True,
                include_utility=show_utility_events,
            )
    else:
        map_col, detail_col = st.columns([1.9, 0.85], gap="medium")
        with map_col:
            st.plotly_chart(
                replay_figure(data, selected_round, selected_second, layers, show_labels),
                width="stretch",
                config={"displayModeBar": False},
            )
        with detail_col:
            event_panel(
                data,
                selected_round,
                selected_second,
                overview=False,
                include_utility=show_utility_events,
            )
    round_rail(data, selected_round)
    timeline_events = build_round_timeline(data, selected_round)
    with st.expander(t('回合走势详情（可选）'), expanded=False):
        st.caption(
            t('阶梯线只表示双方存活人数；菱形、下包、拆包和爆炸均来自本回合 Demo 事件，不是胜率模型。点击事件节点可把回放跳到对应时刻。')
        )
        timeline_state = st.plotly_chart(
            render_round_timeline(
                timeline_events,
                end_second=maximum_second,
                selected_second=selected_second,
            ),
            width="stretch",
            config={"displayModeBar": False},
            key=f"round_timeline_{selected_round}",
            on_select="rerun",
            selection_mode="points",
        )
        selected_points = getattr(getattr(timeline_state, "selection", None), "points", [])
        if selected_points:
            clicked_second = int(round(float(selected_points[0]["x"])))
            if st.session_state[time_key] != clicked_second:
                st.session_state[time_key] = clicked_second
                st.rerun()
    if playback_mode:
        tickrate = int(data.metadata.get("tickrate", 64))
        st.caption(t('播放器显示正向进度与本回合总时长；比赛时钟从 1:55 倒计时，下包后切换为 40 秒炸弹时钟。时间按实际比赛时基 {} tick/s 换算。黄色 = T 方，蓝色 = CT 方；底部回合条严格按获胜阵营着色。道具图层仅用于回放定位，不把常规投掷数量当成效率结论。', tickrate))
    else:
        tickrate = int(data.metadata.get("tickrate", 64))
        st.caption(t('时间从冻结阶段结束后开始，按实际比赛时基 {} tick/s 换算为真实经过秒数。黄色 = T 方，蓝色 = CT 方，红叉 = 被击杀者；空心圆 = 道具最终落点。轨迹显示当前时刻前 8 秒。道具图层仅用于回放定位，不把常规投掷数量当成效率结论。', tickrate))

    # ── 回合经济证据（冻结结束）面板 ──
    # 仅证据回放且 bundle 包含 economy_snapshots 时展示
    if screen == "回放" and data_loaded and evidence_bundle and not data.economy_snapshots.empty:
        round_snaps = data.economy_snapshots.loc[data.economy_snapshots["round"] == selected_round]
        if not round_snaps.empty:
            with st.expander(t('回合经济证据（冻结结束）'), expanded=False):
                st.caption(
                    t('这是冻结结束时的可观测装备与账户余额快照。它支持复核经济标签，但不单独证明队伍的购买意图。')
                )
                for team_name in (data.team_a, data.team_b):
                    team_snaps = round_snaps.loc[round_snaps["team"] == team_name]
                    if team_snaps.empty:
                        continue
                    # Keep the evidence panel consistent with V3's stored
                    # economy label: each side's first round is a pistol
                    # round, rather than an ordinary low-equipment round.
                    team_side = str(team_snaps["side"].iloc[0]).upper()
                    team_side_rounds = rounds_for_side(data, team_name, team_side)
                    team_econ = classify_team_economy(
                        team_snaps,
                        pistol_round=bool(team_side_rounds)
                        and selected_round == min(team_side_rounds),
                    )
                    st.markdown(
                        f"**{html.escape(team_name)}** — "
                        f"{label(team_econ['label_zh'])}（{team_econ['confidence']}）",
                    )
                    st.caption(t(team_econ["reason"]))
                    player_rows = []
                    for _, ps in team_snaps.iterrows():
                        inv_items: list[str] = []
                        try:
                            raw_inv = json.loads(str(ps.get("inventory", "[]"))) if str(ps.get("inventory", "[]")).strip() else []
                        except (json.JSONDecodeError, TypeError):
                            raw_inv = []
                        primary = ""
                        other_gear: list[str] = []
                        grenades: list[str] = []
                        for item in raw_inv:
                            clean = str(item).strip().lower()
                            if clean in _INVENTORY_SKIP:
                                continue
                            if clean in ("ak-47", "m4a4", "m4a1-s", "awp", "famas", "galil ar", "aug", "sg 553", "ssg 08"):
                                primary = str(item)
                            elif clean in ("smoke grenade", "flashbang", "he grenade", "molotov", "incendiary", "decoy"):
                                grenades.append(str(item))
                            else:
                                other_gear.append(str(item))
                        equip_display = primary
                        if grenades:
                            equip_display += " + " + ", ".join(grenades[:3])
                            if len(grenades) > 3:
                                equip_display += "…"
                        if other_gear:
                            equip_display += " · " + ", ".join(other_gear[:2])
                        equip_val = ps.get("current_equip_value")
                        equip_str = f"${int(equip_val):,}" if pd.notna(equip_val) else "—"
                        armor_val = ps.get("armor")
                        armor_str = f"{int(armor_val)}" if pd.notna(armor_val) else "—"
                        helmet_str = "✓" if ps.get("has_helmet") else "—"
                        defuser_str = "✓" if ps.get("has_defuser") else "—"
                        cash_after = ps.get("cash_after_buy")
                        cash_str = f"${int(cash_after):,}" if pd.notna(cash_after) else "—"
                        player_rows.append([
                            html.escape(str(ps.get("player", ""))),
                            html.escape(equip_display) if equip_display else t('仅剩近战'),
                            equip_str,
                            armor_str,
                            helmet_str,
                            defuser_str,
                            cash_str,
                        ])
                    rows_html = "".join(
                        f"<tr><td>{r[0]}</td><td style='font-size:0.78rem;'>{r[1]}</td>"
                        f"<td>{r[2]}</td><td>{r[3]}</td><td>{r[4]}</td><td>{r[5]}</td><td>{r[6]}</td></tr>"
                        for r in player_rows
                    )
                    table_html = (
                        t('<div class="tactical-table-wrap" style="margin-bottom:0.8rem;"><table class="tactical-table"><thead><tr><th>选手</th><th>装备</th><th>装备价值</th><th>护甲</th><th>头盔</th><th>拆包器</th><th>余额</th></tr></thead><tbody>{}</tbody></table></div>', rows_html)
                    )
                    st.markdown(table_html, unsafe_allow_html=True)
        else:
            st.caption(t('当前回合无冻结结束快照数据。'))

# ════════════════════════════════════════════════════════════════════
# 页面 2 — 单场工具
# ════════════════════════════════════════════════════════════════════
elif screen == "单场工具" and tool == "战术模式":
    if not data_loaded:
        st.info(t('请先选择一个已验证比赛，再使用战术模式。'))
        st.stop()
    if data.map_name != "de_mirage":
        st.info(
            t('当前战术模式的中文区域词典与开局结构划分只完成了 Mirage。这场比赛仍可在“回放”和“复盘报告”中查看；在对应地图词典完成前，这里不会套用 Mirage 区域制造错误结论。')
        )
        st.stop()
    st.markdown(
        t('<div class="section-label">本场战术结构 · 证据只对本场负责</div>'),
        unsafe_allow_html=True,
    )
    team_col, side_col = st.columns([1.2, 0.75])
    with team_col:
        focus_team = st.selectbox(t('分析队伍'), [data.team_a, data.team_b])
    with side_col:
        selected_side = st.radio(t('阵营'), ["T", "CT"], horizontal=True)
    st.markdown(t('## 核心：0:20 接触前开局结构'))
    st.caption(
        t('这是战术模式的主证据：只看首次交火前的 0:20 快照。人数结构按存活选手在 A 区、B 区、中路和本方出生点附近的数量组成；T 方直接写“匪家”，CT 方直接写“警家”。只有相同人数结构至少出现两次，才称为本场重复结构。它比较的是区域人数，不要求由同一批选手占据相同点位；它也不解释中期反应或主观战术。')
    )
    early_summary = default_formation_summary(data, focus_team, 20.0)
    default_columns = st.columns(2, gap="medium")
    for row, column in zip(early_summary.itertuples(), default_columns, strict=True):
        with column:
            if int(row.valid_rounds) == 0:
                formation_title = t('没有有效样本')
                formation_summary = t('没有仍在进行且可定位的回合。')
                formation_evidence = t('回合证据：无')
            elif bool(row.is_repeated):
                formation_title = str(row.formation)
                formation_summary = (
                    t('{} 个有效回合中，这一人数结构出现 {} 次（{}）。', int(row.valid_rounds), int(row.count), format(float(row.share), '.0%'))
                )
                formation_evidence = (
                    t('回合证据：')
                    + ", ".join(f"R{int(round_num):02d}" for round_num in row.rounds)
                )
            else:
                formation_title = t('没有重复阵型')
                formation_summary = (
                    t('{} 个有效回合的 0:20 人数结构各不相同；不从单个回合制造默认站位。', int(row.valid_rounds))
                )
                formation_evidence = t('当前完整样本中没有重复证据')
            st.markdown(
                f'<div class="tactical-finding">'
                f'<div class="finding-kicker">{row.side} SIDE / 0:20</div>'
                f'<div class="finding-title">{html.escape(formation_title)}</div>'
                f'<div class="finding-summary">{html.escape(formation_summary)}</div>'
                f'<div class="finding-sample">{html.escape(formation_evidence)}</div>'
                f'</div>',
                unsafe_allow_html=True,
            )

    st.markdown(t('## 首杀转化'))
    st.caption(
        t('首杀转化只回答本场拿到首杀后是否最终赢下回合，不把它包装成地图控制或战术偏好。')
    )
    conversion = entry_conversion_summary(data)
    for row in conversion.itertuples():
        rate = float(row.conversion_rate)
        st.markdown(
            f'<div class="conversion-row">'
            f'<div class="conversion-name">{html.escape(str(row.team))}</div>'
            f'<div class="conversion-track"><div class="conversion-fill" style="width:{rate:.1%}"></div></div>'
            f'<div class="conversion-value">{int(row.converted)}/{int(row.first_kills)} · {rate:.0%}</div>'
            f"</div>",
            unsafe_allow_html=True,
        )

    with st.expander(
        t('辅助视图：多回合位置观测（不代表战术习惯）'),
        expanded=False,
    ):
        time_col, note_col = st.columns([1.1, 2.0])
        with time_col:
            sample_second = st.slider(
                t('热区取样时刻（回合开始后）'), 15, 85, 50, 5
            )
        with note_col:
            st.caption(
                t('黄色/蓝色点是按 A、B、中路和其他区域聚合后的空间概览；这里不研究每秒站位习惯，只帮助定位值得回放的本场位置证据。')
            )

        snapshot_rows = control_snapshot(
            data, focus_team, selected_side, sample_second
        )
        side_rounds = rounds_for_side(data, focus_team, selected_side)
        left, right = st.columns([1.45, 0.85], gap="large")
        with left:
            st.plotly_chart(
                position_snapshot_map(
                    data, focus_team, selected_side, sample_second
                ),
                width="stretch",
                config={"displayModeBar": False},
            )
            st.caption(
                t('{} 本场 {} 方在 {} 的跨回合站位：地图按 A 区、B 区、中路与其他区域聚合；圆越大表示该区域的位置观测占比越高。', focus_team, selected_side, fmt_time(sample_second))
            )
        with right:
            st.markdown(t('### {} 多回合位置观测', fmt_time(sample_second)))
            profile = (
                control_profile(data, focus_team, selected_side, sample_second)
                .head(8)
                .copy()
            )
            if profile.empty:
                st.info(t('这个时刻没有仍在进行且可定位的回合。可以把时间向前调整。'))
            else:
                profile["area"] = profile["area"].map(
                    lambda value: label(AREA_LABEL.get(str(value), str(value)))
                )
                profile["占比"] = profile.pop("share").map("{:.0%}".format)
                profile = profile.rename(
                    columns={"area": t('区域'), "observations": t('位置观测数'), "rounds": t('覆盖回合')}
                )
                render_dark_table(profile)
            st.caption(
                t('中文区域名采用国内赛事与 [5E 玩家版 Mirage 报点](https://csgo.5eplay.com/article/5-eplay-product-mirage-csgo-map-point-table)；游戏本身没有统一的中文报点词典。')
            )
            covered_rounds = int(snapshot_rows["round"].nunique()) if not snapshot_rows.empty else 0
            st.caption(
                t('把 {} 作为 {} 方的 {} 个回合都停在 {}；其中 {} 个回合仍在进行，共得到 {} 条存活位置观测。这里统计的是站位分布，不代表视野、地图控制或队伍偏好；它是双方十名选手互动后的结果。', focus_team, selected_side, len(side_rounds), fmt_time(sample_second), covered_rounds, len(snapshot_rows))
            )

    st.markdown(t('## 首次交火证据'))
    st.caption(
        t('列出 {} 作为 {} 方时每个回合的第一场击杀。位置只用于帮助回放定位；它不解释双方为什么在那里，也不等于固定战术。', focus_team, selected_side)
    )
    contact = opening_contact_evidence(data, focus_team, selected_side)
    if contact.empty:
        st.info(t('当前阵营没有可定位的首次交火事件。'))
    else:
        contact_display = contact.copy()
        contact_display["首杀时间"] = contact_display["seconds"].map(
            lambda value: f"{int(float(value) // 60)}:{float(value) % 60:04.1f}"
        )
        contact_display["首杀方"] = contact_display["first_kill_for"]
        contact_display["位置"] = contact_display.apply(
            lambda row: " → ".join(
                label(AREA_LABEL.get(str(area), str(area))) if str(area) else t('未知')
                for area in (row["killer_area"], row["victim_area"])
            ),
            axis=1,
        )
        contact_display["结果"] = contact_display["won_round"].map(
            {True: t('本队获胜'), False: t('本队失利')}
        )
        render_dark_table(
            contact_display[["round", "首杀时间", "killer", "victim", "首杀方", "位置", "结果"]]
            .rename(columns={"round": t('回合'), "killer": t('击杀者'), "victim": t('被击杀者')})
        )
        contact_rounds = contact["round"].astype(int).tolist()
        contact_col, contact_button_col, contact_note_col = st.columns([1.1, 0.85, 2.3])
        with contact_col:
            selected_contact_round = st.selectbox(
                t('回看首次交火'),
                contact_rounds,
                format_func=lambda value: f"R{int(value):02d}",
                key=f"contact_round_{focus_team}_{selected_side}",
            )
        selected_contact = contact.loc[contact["round"] == selected_contact_round].iloc[0]
        with contact_button_col:
            st.write("")
            st.button(
                t('打开交火回放'),
                key=f"open_contact_{focus_team}_{selected_side}",
                on_click=jump_to_replay,
                args=(int(selected_contact_round), float(selected_contact["seconds"])),
                width="stretch",
            )
        with contact_note_col:
            team_after = (
                t('{} 人 · {}', int(selected_contact['team_alive_after_5s']), zone_label_for_side(str(selected_contact['team_zone_after_5s']), selected_side))
                if pd.notna(selected_contact["team_alive_after_5s"])
                and pd.notna(selected_contact["team_zone_after_5s"])
                else t('样本不足')
            )
            opponent_side = "CT" if selected_side == "T" else "T"
            opponent_after = (
                t('{} 人 · {}', int(selected_contact['opponent_alive_after_5s']), zone_label_for_side(str(selected_contact['opponent_zone_after_5s']), opponent_side))
                if pd.notna(selected_contact["opponent_alive_after_5s"])
                and pd.notna(selected_contact["opponent_zone_after_5s"])
                else t('样本不足')
            )
            st.caption(
                t('跳到 R{} 的首次交火（{}s）；首次交火后约 5 秒：本队 {}，对手 {}。这是状态快照，不是意图判断。', format(int(selected_contact_round), '02d'), format(float(selected_contact['seconds']), '.1f'), team_after, opponent_after)
            )

    st.markdown(t('## 三阶段站位时间线'))
    st.caption(
        t('把同一批回合分别停在 0:20、0:40、1:00，对比站位密度与多人重心。它描述可核对的位置变化，不推断队伍主观战术意图。')
    )
    checkpoints = (20.0, 40.0, 60.0)
    timeline_rows = shape_timeline(data, focus_team, selected_side, checkpoints)
    with st.container(key="checkpoint_maps"):
        checkpoint_columns = st.columns(3, gap="medium")
        for checkpoint, column in zip(checkpoints, checkpoint_columns, strict=True):
            with column:
                stage = timeline_rows.loc[timeline_rows["seconds"] == checkpoint]
                st.markdown(f"### {fmt_time(checkpoint)}")
                st.plotly_chart(
                    position_snapshot_map(
                        data, focus_team, selected_side, int(checkpoint), height=330
                    ),
                    width="stretch",
                    config={"displayModeBar": False},
                )
                if stage.empty:
                    st.caption(t('没有仍在进行且可定位的有效回合。'))
                else:
                    zone_counts = stage["dominant_zone"].value_counts()
                    dominant_zone = str(zone_counts.index[0])
                    dominant_count = int(zone_counts.iloc[0])
                    st.caption(
                        t('{} 个有效回合中，{} 个以{}为多人重心。', len(stage), dominant_count, zone_label_for_side(dominant_zone, selected_side))
                    )

    st.markdown(t('## 逐回合路线矩阵'))
    st.caption(
        t('每行是一个真实回合，每列是同一个经过时刻。单元格只显示当时的多人重心：A = A 区，B = B 区，中 = 中路，散 = 多区并列，{}；“—”表示回合已经结束。', '匪 = 匪家' if selected_side == 'T' else '警 = 警家')
    )
    route_rows = round_routes(data, focus_team, selected_side, checkpoints)
    st.plotly_chart(
        route_matrix_figure(data, focus_team, selected_side, checkpoints),
        width="stretch",
        config={"displayModeBar": False},
    )

    matrix_rounds = route_rows["round"].drop_duplicates().astype(int).tolist()
    if matrix_rounds:
        replay_select_col, replay_button_col, replay_note_col = st.columns([1.1, 0.75, 2.4])
        with replay_select_col:
            matrix_round = st.selectbox(
                t('回看矩阵回合'),
                matrix_rounds,
                format_func=lambda value: f"R{int(value):02d}",
                key=f"route_round_{focus_team}_{selected_side}",
            )
        selected_route = route_rows.loc[
            (route_rows["round"] == matrix_round) & route_rows["available"]
        ]
        replay_second = float(selected_route["seconds"].max()) if not selected_route.empty else 0.0
        with replay_button_col:
            st.write("")
            st.button(
                t('打开回放'),
                key=f"open_route_{focus_team}_{selected_side}",
                on_click=jump_to_replay,
                args=(int(matrix_round), replay_second),
                width="stretch",
            )
        with replay_note_col:
            st.caption(
                t('将跳到 R{} 的 {}；可在播放器时间轴继续逐秒核对人员移动，而不是只看这三个采样点。', format(int(matrix_round), '02d'), fmt_time(replay_second))
            )

    transitions = shape_transitions(data, focus_team, selected_side, checkpoints)
    repeated_transitions = transitions.loc[transitions["count"] >= 2].copy()
    complete_rounds = int(transitions["count"].sum()) if not transitions.empty else 0
    st.markdown(t('### 重复出现的站位序列'))
    if complete_rounds == 0:
        st.info(t('没有同时覆盖三个时刻的完整回合，因此不生成重复出现序列。'))
    elif repeated_transitions.empty:
        st.info(
            t('{} 个完整回合的三阶段路线全部不同。本场没有可重复验证的序列，因此不会把它冒充成“典型战术”。', complete_rounds)
        )
    else:
        st.caption(
            t('只展示至少出现 2 次的完全相同三阶段路线；分母是 {} 个完整回合。相同重心序列不代表选手走位和战术细节完全相同。', complete_rounds)
        )
        for transition_index, transition in repeated_transitions.head(3).iterrows():
            route_label = zone_sequence_label(str(transition["sequence"]), selected_side)
            evidence_rounds = list(transition["rounds"])
            st.markdown(
                t('<div class="tactical-finding"><div class="finding-kicker">重复路线 · 单场</div><div class="finding-title">{}</div><div class="finding-summary">{} 个完整回合重复出现，占完整样本 {}。</div><div class="finding-sample">回合证据：{}</div></div>', html.escape(route_label), int(transition['count']), format(float(transition['share']), '.0%'), html.escape(', '.join((f'R{int(round_num):02d}' for round_num in evidence_rounds)))),
                unsafe_allow_html=True,
            )
            evidence_columns = st.columns(min(6, len(evidence_rounds)))
            for evidence_index, round_num in enumerate(evidence_rounds):
                with evidence_columns[evidence_index % len(evidence_columns)]:
                    st.button(
                        t('回看 R{}', format(int(round_num), '02d')),
                        key=(
                            f"repeat_route_{focus_team}_{selected_side}_"
                            f"{transition_index}_{round_num}"
                        ),
                        help=t('跳到 1:00；可在播放器时间轴继续核对 0:20 与 0:40。'),
                        on_click=jump_to_replay,
                        args=(int(round_num), 60.0),
                        width="stretch",
                    )

    st.markdown(t('## 道具直接事件（有限证据）'))
    st.caption(
        t('这里只保留 Demo 明确记录的 HE/燃烧弹敌方伤害和闪光助攻。烟雾的视线阻断、闪光逼退枪位和协助拿空间都没有可靠事件字段，因此不评分；闪光助攻也只覆盖致盲后形成击杀助攻的极窄场景，不能代表闪光价值。击杀时间窗、下包关联和“使用道具回合胜率”均已删除。')
    )
    all_utility_outcomes = utility_outcome_data(tool_source)
    side_utility_outcomes = all_utility_outcomes.loc[
        (all_utility_outcomes["team"] == focus_team)
        & (all_utility_outcomes["side"] == selected_side)
    ].copy()
    efficiency = utility_efficiency_summary(side_utility_outcomes)
    if efficiency.empty:
        st.info(t('当前队伍与阵营没有可分析的道具事件。'))
    else:
        efficiency_table = efficiency.copy()
        efficiency_table["道具"] = efficiency_table["grenade_type"].map(UTILITY_LABELS).fillna(
            efficiency_table["grenade_type"]
        )
        efficiency_table["有直接事件的投掷"] = efficiency_table["direct_event_throws"].astype(int)
        efficiency_table["敌方伤害"] = efficiency_table["damage_health"].round().astype(int)
        efficiency_table = efficiency_table.rename(
            columns={"flash_assists": t('闪光助攻')}
        )[
            [
                "道具", "有直接事件的投掷", "敌方伤害", "闪光助攻",
            ]
        ]
        render_dark_table(efficiency_table)

        direct_evidence = side_utility_outcomes.loc[
            side_utility_outcomes["damage_health"].gt(0)
            | side_utility_outcomes["flash_assists"].gt(0)
        ].copy()
        available_utility = [
            value
            for value in ("he", "molotov", "flash")
            if value in set(direct_evidence["grenade_type"])
        ]
        if available_utility:
            selected_utility = st.selectbox(
                t('查看直接事件证据'),
                available_utility,
                format_func=utility_formatter,
                key="utility_direct_evidence_type_v3",
            )
            selected_evidence = direct_evidence.loc[
                direct_evidence["grenade_type"] == selected_utility
            ].sort_values(
                ["flash_assists", "damage_health"], ascending=False
            ).head(8)
            st.markdown(t('### {} · 可回放直接事件', label(UTILITY_LABELS[selected_utility])))
            evidence_columns = st.columns(4, gap="small")
            for evidence_index, item in enumerate(selected_evidence.itertuples()):
                direct_bits = []
                if float(item.damage_health) > 0:
                    direct_bits.append(t('敌方伤害 {}', format(float(item.damage_health), '.0f')))
                if int(item.flash_assists) > 0:
                    direct_bits.append(t('闪光助攻 {}', int(item.flash_assists)))
                direct_text = " · ".join(direct_bits)
                with evidence_columns[evidence_index % 4]:
                    st.markdown(
                        t('<div class="tactical-finding"><div class="finding-kicker">R{} / {}</div><div class="finding-title">{}</div><div class="finding-summary">{}</div><div class="finding-sample">Demo 直接记录 · 不推断空间收益或因果</div></div>', format(int(item.round), '02d'), fmt_time(float(item.land_seconds)), html.escape(str(item.thrower)), html.escape(direct_text)),
                        unsafe_allow_html=True,
                    )
                    st.button(
                        t('回看 R{}', format(int(item.round), '02d')),
                        key=f"utility_evidence_{int(item.grenade_id)}",
                        on_click=jump_to_replay,
                        args=(int(item.round), float(item.land_seconds)),
                        width="stretch",
                    )

# ════════════════════════════════════════════════════════════════════
# 页面 3 — 复盘报告
# ════════════════════════════════════════════════════════════════════
elif screen == "单场工具" and tool == "复盘报告":
    if not data_loaded:
        st.info(t('请先选择一个已验证比赛，再使用复盘报告。'))
        st.stop()
    st.markdown(
        t('<div class="section-label">自动复述 · 每条都可回查</div>'),
        unsafe_allow_html=True,
    )
    focus_team = st.selectbox(
        t('复盘对象'),
        [data.team_a, data.team_b] if data else ["—", "—"],
        key="report_team"
    )
    report_col, scope_col = st.columns([1.25, 0.75], gap="large")
    with report_col:
        st.markdown(t('## {} · 本场客观摘要', focus_team))
        st.caption(
            t('这里不从下包点、首杀后站位或回合末路线倒推队伍偏好。既定战术与默认习惯需要同队、同图、多场比赛的接触前样本。')
        )
        contact_frames = []
        if data:
            for report_side in ("T", "CT"):
                side_contact = opening_contact_evidence(data, focus_team, report_side).copy()
            if not side_contact.empty:
                side_contact.insert(1, "side", report_side)
                contact_frames.append(side_contact)
        all_contact = (
            pd.concat(contact_frames, ignore_index=True)
            if contact_frames
            else pd.DataFrame()
        )
        if all_contact.empty:
            st.info(t('本场首次交火证据不足，无法生成摘要 —— 这不代表没有发生交火，而是数据尚不足以可靠定位每次接触。'))
        else:
            own_entries = all_contact.loc[all_contact["first_kill_for"] == "本队"]
            converted = int(own_entries["won_round"].sum())
            summary_cols = st.columns(3, gap="small")
            with summary_cols[0]:
                st.metric(t('可定位首次交火'), t('{} 回合', len(all_contact)))
            with summary_cols[1]:
                st.metric(t('本队拿到首杀'), t('{} 回合', len(own_entries)))
            with summary_cols[2]:
                rate = converted / len(own_entries) if len(own_entries) else 0
                st.metric(t('首杀后赢下'), f"{converted}/{len(own_entries)} · {rate:.0%}")
            st.caption(
                t('这是本场的条件结果：只有在本队实际拿到首杀的回合中统计转化率；它不解释首杀之后采取了什么战术。')
            )
        findings = tactical_findings(focus_team, tool_source)
        if not findings:
            st.info(t('本场没有足够的 T 方先拿首杀样本可汇总；请直接使用回合复盘核对具体过程。'))
        for finding_index, finding in enumerate(findings):
            st.markdown(
                t('<div class="tactical-finding"><div class="finding-kicker">条件结果 · 单场</div><div class="finding-title">{}</div><div class="finding-summary">{}</div><div class="finding-sample">样本数 {} · 点击下方证据回到雷达</div></div>', html.escape(t(finding.title)), html.escape(t(finding.summary)), finding.sample_size),
                unsafe_allow_html=True,
            )
            with st.expander(t('查看 {} 个回合证据', len(finding.evidence)), expanded=finding_index == 0):
                evidence_columns = st.columns(4)
                for evidence_index, item in enumerate(finding.evidence):
                    with evidence_columns[evidence_index % 4]:
                        st.button(
                            f"R{item.round_num:02d} · {fmt_time(item.second)}",
                            help=item.label,
                            key=f"evidence_{focus_team}_{finding.kind}_{evidence_index}_{item.round_num}",
                            on_click=jump_to_replay,
                            args=(item.round_num, item.second),
                            width="stretch",
                        )

        first = first_kill_summary(data)
        st.markdown(t('### 首杀证据表'))
        evidence = first.copy()
        evidence["entry_rate"] = evidence["entry_rate"].map("{:.0%}".format)
        evidence["median_seconds"] = evidence["median_seconds"].map("{:.1f}".format)
        evidence = evidence.rename(
            columns={
                "team": t('队伍'),
                "first_kills": t('首杀'),
                "entry_rate": t('首杀回合占比'),
                "median_seconds": t('首接触中位秒数'),
            }
        )
        render_dark_table(evidence)

        if not all_contact.empty:
            st.markdown(t('### 交火证据索引'))
            contact_display = all_contact.copy()
            contact_display["首杀时间"] = contact_display["seconds"].map(
                lambda value: f"{int(float(value) // 60)}:{float(value) % 60:04.1f}"
            )
            contact_display["首杀区域"] = contact_display.apply(
                lambda row: " → ".join(
                    label(AREA_LABEL.get(str(area), str(area))) if str(area) else t('未知')
                    for area in (row["killer_area"], row["victim_area"])
                ),
                axis=1,
            )
            contact_display["结果"] = contact_display["won_round"].map(
                {True: t('本队获胜'), False: t('本队失利')}
            )
            render_dark_table(
                contact_display[
                    ["side", "round", "首杀时间", "first_kill_for", "killer", "victim", "首杀区域", "结果"]
                ].rename(
                    columns={
                        "side": t('阵营'),
                        "round": t('回合'),
                        "first_kill_for": t('首杀方'),
                        "killer": t('击杀者'),
                        "victim": t('被击杀者'),
                    }
                )
            )
            contact_rounds = all_contact["round"].astype(int).tolist()
            report_select_col, report_button_col, report_note_col = st.columns([1.1, 0.85, 2.3])
            with report_select_col:
                selected_report_round = st.selectbox(
                    t('回看报告证据'),
                    contact_rounds,
                    format_func=lambda value: f"R{int(value):02d}",
                    key=f"report_contact_round_{focus_team}",
                )
            selected_report = all_contact.loc[
                all_contact["round"] == selected_report_round
            ].iloc[0]
            with report_button_col:
                st.write("")
                st.button(
                    t('打开交火回放'),
                    key=f"report_open_contact_{focus_team}",
                    on_click=jump_to_replay,
                    args=(int(selected_report_round), float(selected_report["seconds"])),
                    width="stretch",
                )
            with report_note_col:
                after_text = t('样本不足')
                if pd.notna(selected_report["team_alive_after_5s"]):
                    team_zone = zone_label_for_side(
                        str(selected_report["team_zone_after_5s"]),
                        "T" if selected_report["side"] == "T" else "CT",
                    )
                    opponent_zone = zone_label_for_side(
                        str(selected_report["opponent_zone_after_5s"]),
                        "CT" if selected_report["side"] == "T" else "T",
                    )
                    after_text = (
                        t('本队 {} 人 · {}；对手 {} 人 · {}', int(selected_report['team_alive_after_5s']), team_zone, int(selected_report['opponent_alive_after_5s']), opponent_zone)
                    )
                st.caption(
                    t('R{} 首次交火后约 5 秒：{}。这是状态快照，不是战术意图判断。', format(int(selected_report_round), '02d'), after_text)
                )
    with scope_col:
        st.markdown(t('## V2 边界'))
        st.markdown(
            t('<div class="scope-line"><span class="scope-mark">✓</span><span>一张真实 demo 的雷达复盘</span></div>'),
            unsafe_allow_html=True,
        )
        st.markdown(
            t('<div class="scope-line"><span class="scope-mark">✓</span><span>回合、时间、选手轨迹、击杀与道具图层</span></div>'),
            unsafe_allow_html=True,
        )
        st.markdown(
            t('<div class="scope-line"><span class="scope-mark">✓</span><span>回合事件与条件结果均可跳回证据</span></div>'),
            unsafe_allow_html=True,
        )
        st.markdown(
            t('<div class="scope-line"><span class="scope-mark out">—</span><span>当前缺少：跨比赛默认习惯与既定战术判断</span></div>'),
            unsafe_allow_html=True,
        )
        st.markdown(
            t('<div class="scope-line"><span class="scope-mark out">—</span><span>本页不提供：AI 猜测意图、自动评价战术</span></div>'),
            unsafe_allow_html=True,
        )
        st.markdown(
            t('<div class="scope-line"><span class="scope-mark out">—</span><span>本页不提供：全地图与在线 demo 下载</span></div>'),
            unsafe_allow_html=True,
        )
        st.markdown(
            t('<div style="margin:0.6rem 0 0.2rem;border-top:1px solid var(--border);padding-top:0.45rem;font-weight:600;font-size:0.84rem;line-height:1.5;color:#aeb9c8;">页面分工</div>'),
            unsafe_allow_html=True,
        )
        st.markdown(
            t('<div style="font-size:0.84rem;line-height:1.55;color:#aeb9c8;padding:0.18rem 0;"><b>本页</b>：单场 Demo 的客观摘要、首次交火与条件结果</div>'),
            unsafe_allow_html=True,
        )
        st.markdown(
            t('<div style="font-size:0.84rem;line-height:1.55;color:#aeb9c8;padding:0.18rem 0;"><b>多场样本</b>：同队同图、记录的接触前取样点上的重复结构索引</div>'),
            unsafe_allow_html=True,
        )
        st.markdown(
            t('<div style="font-size:0.84rem;line-height:1.55;color:#aeb9c8;padding:0.18rem 0;"><b>中期站位变化</b>：十名选手共同作用的快照，不是队伍意图</div>'),
            unsafe_allow_html=True,
        )
        st.info(
            t('最终比分已校验：{} {} : {}。本报告只覆盖 {}。', winner, max(score_a, score_b), min(score_a, score_b), data.map_name.replace('de_', '').title())
        )

# ════════════════════════════════════════════════════════════════════
# 页面 4 — 多场样本
# ════════════════════════════════════════════════════════════════════
elif screen == "单场工具" and tool == "多场样本":
    st.markdown(
        t('<div class="section-label">系列证据 · 同队同图接触前样本</div>'),
        unsafe_allow_html=True,
    )
    all_profiles = list(available_research_profiles())
    profile_ids = sorted({str(p["id"]) for p in all_profiles})
    sel_series_id = st.selectbox(
        t('选择队伍 series'),
        profile_ids,
        format_func=bilingual_formatter(lambda: {
            str(p["id"]): f"{p['team']} · {p['season']} · {p['map'].replace('de_','').title()}"
            for p in all_profiles
        }),
        key="series_profile_sel",
    )
    sel_series = next(p for p in all_profiles if p["id"] == sel_series_id)
    try:
        series_meta, opening_samples, opening_profile = load_research_series(str(sel_series["series_dir"]))
    except (FileNotFoundError, json.JSONDecodeError, pd.errors.ParserError) as exc:
        st.error(t('多场样本尚未准备好：{}', exc))
    else:
        team_display = html.escape(str(sel_series["team"]))
        season_display = html.escape(str(sel_series["season"]))
        map_display = html.escape(str(sel_series["map"]).replace("de_", "").title())
        st.markdown(f"## {team_display} · {map_display} · {season_display}")
        st.caption(
            t('这里只观察首次实际交火前、指定秒数仍在场的站位结构。首次交火指首个敌我伤害事件（没有伤害记录时回退到首杀）；人数结构指该样本记录的接触前取样点上仍存活选手的区域计数，二者不是同一时刻。它是可追溯样本，不是默认战术判定；经济分类已可用，可按整队装备特征筛选。')
        )
        st.caption(
            t('这里的“可用样本”不是好回合或坏回合：只表示取样时仍有可定位的存活位置，且首次交火晚于该取样点。Rush 或早交火回合不是无用，只是不能用于估计接触前开局结构。')
        )
        st.markdown(
            t('<div class="series-summary"><span class="stat"><span class="stat-value">{} 场比赛</span></span><span class="stat-divider">|</span><span class="stat"><span class="stat-value">{} 个回合样本</span></span><span class="stat-divider">|</span><span class="stat"><span class="stat-value">{} 个接触前有效样本</span></span><span class="stat-divider">|</span><span class="stat"><span class="stat-value">{}秒取样点</span></span><span class="stat-divider">|</span><span class="stat"><span class="stat-value">已分类</span><span class="stat-label"> 经济范围</span></span></div>', int(series_meta['match_count']), int(series_meta['total_round_samples']), int(series_meta['eligible_precontact_samples']), format(float(series_meta['sample_second']), '.0f')),
            unsafe_allow_html=True,
        )

        side = st.radio(t('查看阵营'), ["T", "CT"], horizontal=True, key="series_side")
        side_profile_all = opening_profile.loc[opening_profile["side"] == side].copy()
        side_profile_all = side_profile_all.sort_values(
            ["sample_count", "match_count", "formation"], ascending=[False, False, True]
        )
        # 图表和证据表只展示前 8 种结构；筛选器必须保留完整 profile，不能丢掉其余结构。
        side_profile = side_profile_all.head(8).copy()
        side_samples = opening_samples.loc[opening_samples["side"] == side].copy()
        valid_side = side_samples.loc[side_samples["sample_eligible"]]
        excluded_side = side_samples.loc[~side_samples["sample_eligible"]]
        series_summary = series_evidence_summary(
            side_samples, opening_profile, side
        )

        st.markdown(t('### 系列证据摘要'))
        if series_summary["top_formation"]:
            top_note = (
                t('{}：{} 回合 · {} 场', formation(str(series_summary['top_formation'])), series_summary['top_formation_count'], series_summary['top_formation_matches'])
            )
        else:
            top_note = "—"
        median_val = (
            f"{series_summary['median_contact_second']:.1f}s"
            if series_summary["median_contact_second"] is not None
            else "—"
        )
        st.markdown(
            t('<div class="series-summary-card"><div class="ss-item"><span class="ss-value">{}</span><span class="ss-label">接触前可用样本</span></div><div class="ss-item"><span class="ss-value">{}</span><span class="ss-label">覆盖比赛</span></div><div class="ss-item"><span class="ss-value">{}</span><span class="ss-label">至少覆盖 3 场比赛</span></div><div class="ss-item"><span class="ss-value">{}</span><span class="ss-label">首次交火中位</span></div><div class="ss-note"><span class="ss-top-label">最高频结构：</span>{}</div></div>', series_summary['eligible_samples'], series_summary['coverage_matches'], series_summary['repeated_3_matches'], median_val, html.escape(top_note)),
            unsafe_allow_html=True,
        )
        st.caption(
            t('这是重复格局索引，不是默认战术结论。上方数字随阵营筛选变化；具体回合可在下方索引中逐条复核。')
        )

        left, right = st.columns([1.45, 0.85], gap="large")
        with left:
            if side_profile.empty:
                st.info(t('{} 方没有可用的接触前阵型样本。', side))
            else:
                figure = go.Figure(
                    go.Bar(
                        x=side_profile["sample_count"],
                        y=side_profile["formation"].map(formation),
                        orientation="h",
                        marker_color=T_COLOR if side == "T" else CT_COLOR,
                        text=side_profile["sample_count"],
                        textposition="outside",
                        hovertemplate=t('阵型 %{y}<br>有效样本 %{x} 个<extra></extra>'),
                    )
                )
                figure.update_layout(
                    height=390,
                    margin=dict(l=0, r=24, t=18, b=8),
                    paper_bgcolor="rgba(0,0,0,0)",
                    plot_bgcolor="rgba(0,0,0,0)",
                    xaxis=dict(title=t('有效回合数'), gridcolor="#293040", zeroline=False),
                    yaxis=dict(title="", autorange="reversed"),
                    font=dict(color="#e1e7ef", family="Inter, sans-serif"),
                    showlegend=False,
                )
                st.plotly_chart(figure, width="stretch", config={"displayModeBar": False})
                st.caption(
                    t('{} 方接触前可用样本 {} 个，覆盖 {} 场比赛；图中只显示出现次数最多的 8 种人数结构。', side, len(valid_side), valid_side['match_id'].nunique())
                )
        with right:
            st.markdown(t('### 样本边界'))
            boundary_rows = pd.DataFrame(
                [
                    {"项目": "有效接触前样本", "数量": int(len(valid_side))},
                    {"项目": "交火过早而排除", "数量": int((excluded_side["exclusion_reason"] == "contact_before_sample").sum())},
                    {"项目": "结束或缺位置", "数量": int((excluded_side["exclusion_reason"] == "round_ended_or_missing_position").sum())},
                ]
            )
            render_dark_table(boundary_rows)
            st.caption(
                t('排除的回合不会用最后位置补齐。早于采样时刻已交火的回合，其位置已受对抗影响，不能作为接触前开局结构的证据。')
            )

        st.markdown('<hr class="section-divider">', unsafe_allow_html=True)
        st.markdown(t('### 🎯 回合样本索引'))
        # 可用人数结构列表（来自 profile）
        # "全部结构" stays the sentinel value; format_func renders the label.
        formation_options = ["全部结构"] + sorted(
            side_profile_all["formation"].dropna().unique().tolist()
        )
        # 至少覆盖 3 场比赛的 formation 集合
        repeated_3_formations = set(
            side_profile_all.loc[
                side_profile_all["match_count"] >= 3, "formation"
            ].dropna().unique()
        )
        # 筛选控件：比赛范围 / 人数结构 / 复选框组
        # 构建人类可读的比赛标签：赛事 · vs 对手 · 日期
        unique_match_ids = sorted(side_samples["match_id"].dropna().unique().tolist())
        match_labels = {}
        for mid in unique_match_ids:
            row = side_samples.loc[side_samples["match_id"] == mid].iloc[0]
            match_labels[mid] = f"{row['event']} · vs {row['opponent']} · {row['date']}"
        filter_top, filter_bottom = st.columns([1.3, 1.0], gap="medium")
        match_options = [t('全部比赛')] + unique_match_ids
        with filter_top:
            selected_match = st.selectbox(
                t('比赛范围'),
                match_options,
                format_func=_match_formatter(match_labels),
                key=f"series_match_filter_{side}",
            )
        with filter_bottom:
            selected_formation = st.selectbox(
                t('人数结构'),
                formation_options,
                format_func=_formation_option,
                key=f"series_formation_filter_{side}",
            )
        filter_check_cols = st.columns(2, gap="small")
        with filter_check_cols[0]:
            only_valid = st.checkbox(
                t('只看接触前可用样本'),
                value=True,
                key=f"series_valid_filter_{side}",
            )
        with filter_check_cols[1]:
            only_repeated = st.checkbox(
                t('只看“至少覆盖 3 场比赛”的结构'),
                value=False,
                key=f"series_repeated_filter_{side}",
            )
        st.caption(
            t('“至少覆盖 3 场比赛”表示同一接触前人数结构在至少 3 场不同比赛出现，不是一场比赛重复三次，也不代表默认战术。')
        )
        # 组合筛选
        indexed_samples = side_samples.copy()
        if selected_match != "全部比赛":
            indexed_samples = indexed_samples.loc[indexed_samples["match_id"] == selected_match]
        if selected_formation != "全部结构":
            indexed_samples = indexed_samples.loc[indexed_samples["formation"] == selected_formation]
        if only_valid:
            indexed_samples = indexed_samples.loc[indexed_samples["sample_eligible"]]
        if only_repeated:
            indexed_samples = indexed_samples.loc[
                indexed_samples["formation"].isin(repeated_3_formations)
            ]
        # 排序并截断显示
        indexed_samples = indexed_samples.sort_values(["date", "round"]).head(30).copy()
        # 筛选摘要行
        match_count_display = indexed_samples["match_id"].nunique() if not indexed_samples.empty else 0
        st.markdown(
            t('<div class="filter-summary">{} 条样本 · 覆盖 {} 场比赛</div>', len(indexed_samples), match_count_display),
            unsafe_allow_html=True,
        )
        if indexed_samples.empty:
            st.info(t('当前筛选条件没有样本。尝试放宽比赛或结构筛选，或切换阵营。'))
        else:
            indexed_samples["首次交火"] = indexed_samples["contact_second"].map(
                lambda value: "—" if pd.isna(value) else f"{float(value):.1f}s"
            )
            indexed_samples["样本状态"] = indexed_samples["sample_eligible"].map(
                {True: t('有效'), False: t('排除')}
            )
            indexed_samples["接触前人数结构"] = indexed_samples["formation"].fillna("—")
            render_dark_table(
                indexed_samples[
                    ["event", "opponent", "date", "round", "首次交火", "接触前人数结构", "样本状态"]
                ].rename(
                    columns={
                        "event": t('赛事'),
                        "opponent": t('对手'),
                        "date": t('日期'),
                        "round": t('回合'),
                    }
                )
            )
            st.caption(
                t('当前显示 {} 条样本（最多 30 条）。这里是跨比赛索引：可看到赛事、回合号、首次交火时间和接触前人数结构；完整过程请在“回放”中选择对应本地比赛后复核。', len(indexed_samples))
            )

        st.markdown('<hr class="section-divider">', unsafe_allow_html=True)
        st.markdown(t('### 📊 阵型证据表'))
        if side_profile.empty:
            st.info(t('没有阵型证据表可显示。'))
        else:
            evidence_table = side_profile[["formation", "sample_count", "match_count", "sample_share"]].copy()
            evidence_table["sample_share"] = evidence_table["sample_share"].map("{:.0%}".format)
            evidence_table = evidence_table.rename(
                columns={
                    "formation": t('接触前人数结构'),
                    "sample_count": t('有效回合数'),
                    "match_count": t('覆盖比赛数'),
                    "sample_share": t('在本阵营有效样本中的占比'),
                }
            )
            render_dark_table(evidence_table)
            st.caption(
                t('同一人数结构跨多场出现，只说明它是值得回看的重复格局。没有经济局分类、暂停信息和队内语音时，不能从姿势分布推断既定战术。')
            )

# ════════════════════════════════════════════════════════════════════
# 页面 5 — 研究工作台（V3 跨队比较）
# ════════════════════════════════════════════════════════════════════
elif screen == "研究工作台":
    research_profiles = list(available_research_profiles())
    research_map_count = len({
        map_name
        for map_name in {str(profile["map"]) for profile in research_profiles}
        if len({
            _research_team_key(profile["team"])
            for profile in research_profiles
            if profile["map"] == map_name
        }) >= 2
    })
    research_team_count = len({_research_team_key(profile["team"]) for profile in research_profiles})
    st.markdown(
        t('<div class="section-label">研究工作台 · 同图跨队接触前结构比较</div>'),
        unsafe_allow_html=True,
    )
    st.markdown(
        t('\n        <div class="workspace-command">\n          <div class="workspace-command-copy">\n            <div class="workspace-command-title">先发现差异，再回到具体回合验证。</div>\n            <div class="workspace-command-summary">\n              将同一地图、相同阵营与经济状态下的接触前结构放到同一口径中比较。\n              这里不猜战术意图，只把重复格局、样本覆盖和可回放证据组织成一条审计路径。\n            </div>\n          </div>\n          <div class="workspace-command-stats">\n            <div class="workspace-command-stat">\n              <span class="stat-name">已验证系列</span>\n              <span class="stat-number">{}</span>\n            </div>\n            <div class="workspace-command-stat">\n              <span class="stat-name">样本内队伍</span>\n              <span class="stat-number">{}</span>\n            </div>\n            <div class="workspace-command-stat is-live">\n              <span class="stat-name">可比较地图</span>\n              <span class="stat-number">{}</span>\n            </div>\n          </div>\n        </div>\n        ', len(research_profiles), research_team_count, research_map_count),
        unsafe_allow_html=True,
    )
    st.markdown(
        t('<div class="workspace-step"><span>确定比较口径</span></div>'),
        unsafe_allow_html=True,
    )
    st.markdown(
        t('\n        <div class="workspace-scope-label">\n          <div>\n            <div class="scope-title">构建比较</div>\n            <div class="scope-copy">固定地图与双方阵容期，再选择阵营和经济状态。</div>\n          </div>\n          <div class="scope-state">已验证本地系列</div>\n        </div>\n        '),
        unsafe_allow_html=True,
    )
    research_ready = len(research_profiles) >= 2
    selected_profile_a: dict[str, str | int] | None = None
    selected_profile_b: dict[str, str | int] | None = None

    if not research_ready:
        st.info(t('当前没有两份可比较的本地 team-map series。请先导入并校验至少两支队伍在同一地图上的完整样本。'))
    else:
        map_values = sorted(
            map_name for map_name in {str(profile["map"]) for profile in research_profiles}
            if len({_research_team_key(profile["team"]) for profile in research_profiles if profile["map"] == map_name}) >= 2
        )
        default_map = "de_mirage" if "de_mirage" in map_values else map_values[0]
        if st.session_state.get("research_map") not in map_values:
            st.session_state["research_map"] = default_map
        scope_top, scope_team_a, scope_vs, scope_team_b = st.columns([0.9, 1.35, 0.25, 1.35], gap="small")
        with scope_top:
            selected_map = st.selectbox(
                t('地图'),
                map_values,
                format_func=lambda value: str(value).replace("de_", "").title(),
                key="research_map",
            )
        map_profiles = [profile for profile in research_profiles if profile["map"] == selected_map]
        profile_ids = [str(profile["id"]) for profile in map_profiles]
        default_a = next(
            (
                str(profile["id"])
                for profile in map_profiles
                if _research_team_key(profile["team"]) == "falcons"
            ),
            profile_ids[0],
        )
        if st.session_state.get("research_team_a") not in profile_ids:
            st.session_state["research_team_a"] = default_a
        with scope_team_a:
            selected_a_id = st.selectbox(
                t('队伍 A'),
                profile_ids,
                format_func=bilingual_formatter(lambda: _profile_formatter(map_profiles)),
                key="research_team_a",
            )
        selected_profile_a = next(profile for profile in map_profiles if profile["id"] == selected_a_id)
        candidate_b = [
            profile for profile in map_profiles
            if _research_team_key(profile["team"]) != _research_team_key(selected_profile_a["team"])
        ]
        with scope_vs:
            st.markdown("<div style='padding-top:1.8rem;text-align:center;color:var(--muted);font-weight:700;'>VS</div>", unsafe_allow_html=True)
        if candidate_b:
            candidate_b_ids = [str(profile["id"]) for profile in candidate_b]
            default_b = next(
                (
                    str(profile["id"])
                    for profile in candidate_b
                    if _research_team_key(profile["team"]) == "spirit"
                ),
                candidate_b_ids[0],
            )
            if st.session_state.get("research_team_b") not in candidate_b_ids:
                st.session_state["research_team_b"] = default_b
            with scope_team_b:
                selected_b_id = st.selectbox(
                    t('队伍 B'),
                    candidate_b_ids,
                    format_func=bilingual_formatter(
                        lambda: _profile_formatter(candidate_b)
                    ),
                    key="research_team_b",
                )
            selected_profile_b = next(profile for profile in candidate_b if profile["id"] == selected_b_id)
        else:
            research_ready = False
            with scope_team_b:
                st.caption(t('该地图暂无第二份可比较 series'))

    filter_side, filter_economy = st.columns([0.7, 1.3], gap="medium")
    with filter_side:
        side = st.radio(t('查看阵营'), ["T", "CT"], horizontal=True, key="v3_side")
    # ── 经济状态筛选（只影响当前选中的两份 series） ──
    with filter_economy:
        economy_options = _economy_options()
        economy_key = f"v3_economy_{side}"
        # A language switch leaves the previous run's value on the widget.  Map a
        # stale value onto its equivalent in the new language; only if there is
        # no equivalent does the control fall back to the first option.
        if st.session_state.get(economy_key) not in economy_options:
            stale = st.session_state.get(economy_key)
            recovered = _ECONOMY_FROM_LABEL.get(stale) or _ECONOMY_TO_ENGLISH.get(stale)
            if recovered is not None:
                recovered_label = ECONOMY_FILTER_LABELS.get(recovered, recovered)
                st.session_state[economy_key] = (
                    recovered_label if recovered_label in economy_options else economy_options[0]
                )
            else:
                st.session_state[economy_key] = economy_options[0]
        economy_filter = st.selectbox(
            t('经济状态'),
            economy_options,
            key=economy_key,
        )
    # The widget holds a rendered label; recover the internal class name.
    # ECONOMY_FILTER_LABELS maps class → label, so invert it at lookup time.
    economy_value = _ECONOMY_TO_ENGLISH.get(economy_filter) or next(
        (cls for cls, rendered in ECONOMY_FILTER_LABELS.items() if rendered == economy_filter),
        None,
    )
    obs_second = _OBSERVATION_SECONDS.get(economy_value, 20)
    st.caption(
        t('经济标签描述冻结结束时的装备证据，不等于购买意图或默认战术。当前观察秒数：{} 秒（{}时取样时刻为冻结后 {} 秒）。', obs_second, label(economy_filter), obs_second)
    )

    if research_ready and selected_profile_a and selected_profile_b:
        left_coverage = coverage_tier_label(
            str(selected_profile_a.get("coverage_tier", ""))
        )
        right_coverage = coverage_tier_label(
            str(selected_profile_b.get("coverage_tier", ""))
        )
        map_display = str(selected_profile_a["map"]).replace("de_", "").upper()
        st.markdown(
            t('\n            <div class="workspace-duel">\n              <div class="workspace-duel-team">\n                <div class="workspace-duel-side">队伍 A / 本地系列</div>\n                <div class="workspace-duel-name">{}</div>\n                <div class="workspace-duel-meta">\n                  Series 总计 · <strong>{} 场</strong> ·\n                  {} 个有效样本 ·\n                  {}\n                </div>\n              </div>\n              <div class="workspace-duel-center">\n                <div class="workspace-duel-map">{}</div>\n                <div class="workspace-duel-context side-{}">\n                  {} side · {} · {}s\n                </div>\n              </div>\n              <div class="workspace-duel-team right">\n                <div class="workspace-duel-side">队伍 B / 本地系列</div>\n                <div class="workspace-duel-name">{}</div>\n                <div class="workspace-duel-meta">\n                  Series 总计 · <strong>{} 场</strong> ·\n                  {} 个有效样本 ·\n                  {}\n                </div>\n              </div>\n            </div>\n            ', html.escape(str(selected_profile_a['team'])), int(selected_profile_a['match_count']), int(selected_profile_a['eligible_samples']), html.escape(left_coverage), html.escape(map_display), html.escape(side.lower()), html.escape(side), html.escape(label(economy_filter)), obs_second, html.escape(str(selected_profile_b['team'])), int(selected_profile_b['match_count']), int(selected_profile_b['eligible_samples']), html.escape(right_coverage)),
            unsafe_allow_html=True,
        )
        st.caption(
            t('比较只在同一张地图、相同阵营和接触前取样口径下进行。队伍与阵容期来自本地已验证的 series；新增队伍或地图后才会自动成为可选范围。')
        )

    if not research_ready or not selected_profile_a or not selected_profile_b:
        st.info(
            t('当前比较范围没有两份可用的同图 series。先在上方选择两支有本地完整样本的队伍，或导入新的已校验 team-map series。')
        )
    else:
        try:
            _, left_samples, _ = load_research_series(str(selected_profile_a["series_dir"]))
            _, right_samples, _ = load_research_series(str(selected_profile_b["series_dir"]))
        except (FileNotFoundError, json.JSONDecodeError, pd.errors.ParserError, UnicodeError) as exc:
            st.error(t('跨队比较数据读取失败：{}', exc))
        else:
            team_samples = {
                str(selected_profile_a["team"]): left_samples,
                str(selected_profile_b["team"]): right_samples,
            }
            missing_teams = [
                team for team, samples in team_samples.items()
                if "economy_label" not in samples.columns
            ]
            if missing_teams:
                st.info(
                    t('⚠ {} 数据的 `economy_label` 列不存在，经济状态筛选已跳过。如需经济分类，请运行 Codex 经济快照流程。', '、'.join(missing_teams))
                )
            profiles = {
                team: opening_profile_for_comparison(samples, side)
                for team, samples in team_samples.items()
            }

            def _eligible_count(frame: pd.DataFrame) -> int:
                flag = frame["sample_eligible"].astype(str).str.lower().eq("true")
                mask = (
                    frame["side"].eq(side)
                    & flag
                    & frame["formation"].notna()
                )
                if economy_value and "economy_label" in frame.columns:
                    mask = mask & frame["economy_label"].eq(economy_value)
                return int(len(frame.loc[mask]))

            team_names = list(team_samples)
            left_team, right_team = team_names[0], team_names[1]
            left_prefix = left_team.lower().replace(" ", "_")
            right_prefix = right_team.lower().replace(" ", "_")
            left_count_key = f"{left_prefix}_sample_count"
            left_match_key = f"{left_prefix}_match_count"
            left_share_key = f"{left_prefix}_sample_share"
            right_count_key = f"{right_prefix}_sample_count"
            right_match_key = f"{right_prefix}_match_count"
            right_share_key = f"{right_prefix}_sample_share"
            comparison = compare_opening_profiles(team_samples, side, economy=economy_value)
            obs_label = _obs_label(economy_value)

            valid_stats: dict[str, int] = {}
            coverage_stats: dict[str, int] = {}
            contact_stats: dict[str, str] = {}
            for team in team_samples:
                valid_stats[team] = _eligible_count(team_samples[team])
                coverage_mask = (
                    team_samples[team]["side"].eq(side)
                    & team_samples[team]["sample_eligible"].astype(str).str.lower().eq("true")
                )
                if economy_value and "economy_label" in team_samples[team].columns:
                    coverage_mask = coverage_mask & team_samples[team]["economy_label"].eq(economy_value)
                coverage_stats[team] = int(
                    team_samples[team].loc[coverage_mask]["match_id"].nunique()
                )
                weighted_contact = pd.to_numeric(
                    team_samples[team].loc[coverage_mask]["contact_second"],
                    errors="coerce",
                ).dropna()
                contact_stats[team] = (
                    f"{weighted_contact.median():.1f}s"
                    if not weighted_contact.empty
                    else "—"
                )

            st.markdown(
                t('<div class="workspace-step"><span>读取最强信号</span></div>'),
                unsafe_allow_html=True,
            )
            st.markdown(t('### 同口径开局结构比较'))
            st.caption(
                t('以下只比较 {} 秒时仍未发生首次交火的有效样本。频率是描述性分布，不表示默认战术；首次交火时间只作为同一批样本的另一项可核验指标。', obs_second)
            )

            if not comparison.empty:
                strongest_index = comparison["share_delta"].abs().idxmax()
                strongest = comparison.loc[strongest_index]
                strongest_delta = float(strongest["share_delta"])
                signal_team = left_team if strongest_delta >= 0 else right_team
                signal_value = abs(strongest_delta)
                left_signal_share = float(strongest[left_share_key])
                right_signal_share = float(strongest[right_share_key])
                left_signal_count = int(strongest[left_count_key])
                right_signal_count = int(strongest[right_count_key])
                left_signal_matches = int(strongest[left_match_key])
                right_signal_matches = int(strongest[right_match_key])
                signal_formation = html.escape(formation(str(strongest["formation"])))
                signal_scope_warning = (
                    t('至少一侧只覆盖 1 场比赛，优先把它视为待复核线索。')
                    if left_signal_matches <= 1 or right_signal_matches <= 1
                    else t('双方均有跨比赛覆盖，可以继续下钻到具体回合复核。')
                )
                st.markdown(
                    t('\n                    <div class="workspace-signal">\n                      <div class="workspace-signal-main">\n                        <div class="workspace-signal-kicker">最大描述性差异 · {}</div>\n                        <div class="workspace-signal-title">\n                          {}\n                          <span class="workspace-signal-value">{}</span>\n                        </div>\n                        <div class="workspace-signal-copy">\n                          当前样本中，{} 在这一结构上的占比更高。\n                          {} 为 {}，\n                          {} 为 {}。\n                        </div>\n                      </div>\n                      <div class="workspace-signal-note">\n                        <strong>该结构的证据覆盖</strong>\n                        {}：{} 个样本 / {} 场<br>\n                        {}：{} 个样本 / {} 场<br>\n                        {}\n                      </div>\n                    </div>\n                    ', obs_label, signal_formation, format(signal_value, '.0%'), html.escape(signal_team), html.escape(left_team), format(left_signal_share, '.0%'), html.escape(right_team), format(right_signal_share, '.0%'), html.escape(left_team), left_signal_count, left_signal_matches, html.escape(right_team), right_signal_count, right_signal_matches, html.escape(signal_scope_warning)),
                    unsafe_allow_html=True,
                )
                st.caption(
                    t('最强差异只用于决定先看哪一组证据；它不是统计显著性结论，也不直接等于战队的固定默认战术。')
                )
            else:
                st.info(t('{} 方暂无可比较的有效结构样本。', side))

            metrics_html = (
                t('<div class="workspace-metric-grid"><div class="workspace-metric"><div class="workspace-metric-label">{} · {} samples</div><div class="workspace-metric-value">{} / {}</div><div class="workspace-metric-note">有效样本 / 覆盖比赛</div></div><div class="workspace-metric"><div class="workspace-metric-label">{} · {} samples</div><div class="workspace-metric-value">{} / {}</div><div class="workspace-metric-note">有效样本 / 覆盖比赛</div></div><div class="workspace-metric"><div class="workspace-metric-label">{} first contact</div><div class="workspace-metric-value">{}</div><div class="workspace-metric-note">有效样本内的首次交火中位</div></div><div class="workspace-metric"><div class="workspace-metric-label">{} first contact</div><div class="workspace-metric-value">{}</div><div class="workspace-metric-note">有效样本内的首次交火中位</div></div></div>', html.escape(left_team), html.escape(side), valid_stats[left_team], coverage_stats[left_team], html.escape(right_team), html.escape(side), valid_stats[right_team], coverage_stats[right_team], html.escape(left_team), html.escape(contact_stats[left_team]), html.escape(right_team), html.escape(contact_stats[right_team]))
            )
            st.markdown(metrics_html, unsafe_allow_html=True)

            st.markdown(
                t('<div class="workspace-step"><span>看分布与证据</span></div>'),
                unsafe_allow_html=True,
            )
            st.markdown(t('### {}人数结构并列表', obs_label))
            if comparison.empty:
                st.caption(t('没有可生成的结构分布表；请切换阵营、经济状态或比较队伍。'))
            else:
                table = comparison[
                    [
                        "formation",
                        left_count_key,
                        left_match_key,
                        left_share_key,
                        right_count_key,
                        right_match_key,
                        right_share_key,
                        "share_delta",
                    ]
                ].copy()
                # Build HTML table rows with color-coded share_delta.
                rows_html = ""
                for _, row in table.iterrows():
                    left_cell = (
                        f"{int(row[left_count_key])} · "
                        f"{float(row[left_share_key]):.0%}"
                    )
                    right_cell = (
                        f"{int(row[right_count_key])} · "
                        f"{float(row[right_share_key]):.0%}"
                    )
                    coverage_cell = (
                        f"{int(row[left_match_key])} / "
                        f"{int(row[right_match_key])}"
                    )
                    delta_raw = float(row["share_delta"])
                    if delta_raw > 0:
                        delta_class = "v3-delta-pos"
                        delta_text = f"+{delta_raw:.0%}"
                    elif delta_raw < 0:
                        delta_class = "v3-delta-neg"
                        delta_text = f"{delta_raw:.0%}"
                    else:
                        delta_class = "v3-delta-zero"
                        delta_text = "0%"
                    delta_cell = f'<span class="{delta_class}">{delta_text}</span>'
                    rows_html += (
                        f"<tr>"
                        f"<td>{html.escape(formation(str(row['formation'])))}</td>"
                        f"<td>{html.escape(left_cell)}</td>"
                        f"<td>{html.escape(right_cell)}</td>"
                        f"<td>{html.escape(coverage_cell)}</td>"
                        f"<td>{delta_cell}</td>"
                        f"</tr>"
                    )
                table_html = (
                    t('<div class="tactical-table-wrap"><table class="tactical-table"><thead><tr><th>{}人数结构</th><th>{} 样本 · 占比</th><th>{} 样本 · 占比</th><th>覆盖场数 {} / {}</th><th>占比差（{}−{}）</th></tr></thead><tbody>{}</tbody></table></div>', obs_label, html.escape(left_team), html.escape(right_team), html.escape(left_team), html.escape(right_team), html.escape(left_team), html.escape(right_team), rows_html)
                )
                st.markdown(table_html, unsafe_allow_html=True)
                st.caption(
                    t('样本数和占比保留分母与归一化频率；覆盖场数用于判断是否跨比赛重复出现。占比差 = {} 占比 − {} 占比；正值只表示前者在当前样本中占比更高。', left_team, right_team)
                )

            st.markdown('<hr class="section-divider">', unsafe_allow_html=True)
            st.markdown(
                t('<div class="workspace-step"><span>回到原始回合</span></div>'),
                unsafe_allow_html=True,
            )
            st.markdown(t('### 回合证据索引'))
            st.caption(
                t('这里把比较结果落到赛事、对手、日期和回合号。选中一条后可以载入对应的本地 bundle，回到真实回合复核。')
            )
            formation_options = ["全部结构"] + comparison["formation"].tolist()
            default_evidence_formation = (
                str(strongest["formation"])
                if not comparison.empty
                else t('全部结构')
            )
            # The key is language-scoped so a switch creates a fresh widget; the
            # default-seeding below must use the same key the widget reads.
            evidence_formation_key = f"v3_evidence_formation_{side}"
            if st.session_state.get(evidence_formation_key) not in formation_options:
                st.session_state[evidence_formation_key] = default_evidence_formation
            evidence_top, evidence_bottom = st.columns([1.2, 1.0], gap="medium")
            with evidence_top:
                both_teams_label = t('两队')
                team_options = [both_teams_label, *team_names]
                if st.session_state.get(f"v3_evidence_team_{side}") not in team_options:
                    st.session_state[f"v3_evidence_team_{side}"] = team_options[0]
                evidence_team = st.selectbox(
                    t('证据队伍'),
                    team_options,
                    key=f"v3_evidence_team_{side}",
                )
                evidence_team = both_teams_label if evidence_team == both_teams_label else evidence_team
            with evidence_bottom:
                evidence_formation = st.selectbox(
                    t('证据结构'),
                    formation_options,
                    format_func=_formation_option,
                    key=evidence_formation_key,
                )
            evidence = comparison_evidence(
                team_samples,
                side,
                formation=evidence_formation,
                team=evidence_team,
                economy=economy_value,
                limit=40,
            )
            if evidence.empty:
                # evidence_team is already the internal key ("两队" / team name).
                team_label = t('两队') if evidence_team == "两队" else evidence_team
                structure_note = (
                    t('，结构「{}」', formation(evidence_formation)) if evidence_formation != "全部结构" else ""
                )
                st.info(
                    t('{} 方 · {}{}：没有匹配的具体回合证据。 尝试选择「全部结构」或「两队」，或切换到另一阵营。', side, team_label, structure_note)
                )
            else:
                evidence_display = evidence.copy()
                evidence_display["contact_second"] = evidence_display["contact_second"].map(
                    lambda value: "—" if pd.isna(value) else f"{float(value):.1f}s"
                )
                # Attach economy info from source samples
                evidence_display["economy_label"] = t('不确定')
                evidence_display["economy_confidence"] = ""
                for idx, ev_row in evidence.iterrows():
                    src_team = ev_row["team"]
                    src_samples = team_samples.get(src_team)
                    if src_samples is not None and "economy_label" in src_samples.columns:
                        src_match = src_samples.loc[
                            src_samples["match_id"].eq(ev_row["match_id"])
                            & src_samples["round"].eq(ev_row["round"])
                        ]
                        if not src_match.empty:
                            label_raw = src_match["economy_label"].iloc[0]
                            evidence_display.at[idx, "economy_label"] = label(ECONOMY_LABEL_ZH.get(str(label_raw), str(label_raw)))
                            if "economy_confidence" in src_samples.columns:
                                evidence_display.at[idx, "economy_confidence"] = str(src_match["economy_confidence"].iloc[0])
                display_columns = ["team", "event", "opponent", "date", "round", "side", "formation", "economy_label", "economy_confidence", "contact_second"]
                evidence_display["formation"] = evidence_display["formation"].map(formation)
                with st.expander(
                    t('展开完整证据索引 · {} 条', len(evidence_display)),
                    expanded=False,
                ):
                    render_dark_table(
                        evidence_display[display_columns].rename(
                            columns={
                                "team": t('战队'),
                                "event": t('赛事'),
                                "opponent": t('对手'),
                                "date": t('日期'),
                                "round": t('回合'),
                                "side": t('阵营'),
                                "formation": t('{}人数结构', obs_label),
                                "economy_label": t('经济状态'),
                                "economy_confidence": t('置信度'),
                                "contact_second": t('首次交火'),
                            }
                        )
                    )
                bundle_index = research_replay_bundle_index(
                    tuple(
                        str(profile["manifest"])
                        for profile in (selected_profile_a, selected_profile_b)
                    )
                )
                evidence_choices = list(range(len(evidence)))
                selected_evidence = st.selectbox(
                    t('选择一条回合证据'),
                    evidence_choices,
                    format_func=lambda index: (
                        f"{evidence.iloc[index]['team']} · {evidence.iloc[index]['event']} · "
                        f"vs {evidence.iloc[index]['opponent']} · R{int(evidence.iloc[index]['round']):02d}"
                    ),
                    key=f"v3_evidence_row_{side}",
                )
                selected_row = evidence.iloc[int(selected_evidence)]
                ct_val = selected_row["contact_second"]
                ct_display = "—" if pd.isna(ct_val) else f"{float(ct_val):.1f}s"
                raw_date = selected_row.get("date")
                date_display = (
                    t('日期未知')
                    if pd.isna(raw_date)
                    or str(raw_date).strip().casefold() in {"", "nan", "nat", "none"}
                    else html.escape(str(raw_date))
                )
                # Look up economy info for the selected row from source samples
                sel_team = str(selected_row["team"])
                sel_samples = team_samples.get(sel_team)
                sel_econ_label = t('不确定')
                sel_econ_conf = ""
                if sel_samples is not None and "economy_label" in sel_samples.columns:
                    sel_match = sel_samples.loc[
                        sel_samples["match_id"].eq(selected_row["match_id"])
                        & sel_samples["round"].eq(selected_row["round"])
                    ]
                    if not sel_match.empty:
                        raw_label = sel_match["economy_label"].iloc[0]
                        sel_econ_label = label(ECONOMY_LABEL_ZH.get(str(raw_label), str(raw_label)))
                        if "economy_confidence" in sel_samples.columns:
                            sel_econ_conf = str(sel_match["economy_confidence"].iloc[0])
                econ_display = f"{sel_econ_label}" + (f" · {sel_econ_conf}" if sel_econ_conf else "")
                st.markdown(
                    t('<div class="v3-evidence-preview"><span class="v3-ev-label">选中记录</span><br>{} · {} · vs {} · {} · R{} · {} · 首次交火 {} · {}</div>', html.escape(str(selected_row['team'])), html.escape(str(selected_row['event'])), html.escape(str(selected_row['opponent'])), date_display, format(int(selected_row['round']), '02d'), html.escape(formation(str(selected_row['formation']))), ct_display, html.escape(econ_display)),
                    unsafe_allow_html=True,
                )
                selected_bundle = bundle_index.get(str(selected_row["match_id"]))
                if selected_bundle and st.button(
                    t('打开这条回合证据'),
                    key=f"v3_open_evidence_{side}",
                    type="primary",
                ):
                    jump_to_series_replay(selected_bundle, int(selected_row["round"]))
                    st.rerun()
                elif not selected_bundle:
                    st.warning(t('这条记录没有找到对应的本地 bundle，保留索引但不伪造回放入口。'))

    # 证据边界 — 无论数据是否就绪都显示
    st.markdown(t('### 证据边界'))
    st.markdown(
        t('<div class="scope-line"><span class="scope-mark">✓</span><span>每条发现带比赛数、有效回合数和具体回合索引</span></div>'),
        unsafe_allow_html=True,
    )
    st.markdown(
        t('<div class="scope-line"><span class="scope-mark">✓</span><span>接触前人数结构（秒数随经济状态在 12–20 秒之间）与首次交火时间的描述性比较</span></div>'),
        unsafe_allow_html=True,
    )
    st.markdown(
        t('<div class="scope-line"><span class="scope-mark out">—</span><span>重复出现的结构不等于默认战术</span></div>'),
        unsafe_allow_html=True,
    )
    st.markdown(
        t('<div class="scope-line"><span class="scope-mark out">—</span><span>中期站位变化不做队伍意图推断</span></div>'),
        unsafe_allow_html=True,
    )
    st.markdown(
        t('<div class="scope-line"><span class="scope-mark">✓</span><span>当前比较筛选开放：手枪局 / 全起 / 半起 / 刚枪 / 经济局；混合与不确定标签保留在数据中，但不进入当前比较筛选</span></div>'),
        unsafe_allow_html=True,
    )
