"""Flat, deduplicated match discovery across all validated team-map manifests.

Historically users had to hunt through 117 flat ``team × map`` series entries
just to open one match replay, and the same match showed up twice (once under
each team).  This module collapses those manifest entries into one searchable
catalog keyed by ``(canonical_bundle_or_match_id, map_name)`` so users can
filter directly by map, team, event, date, keyword, or local playability.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from .research_catalog import ResearchProfile, canonical_team_key


@dataclass(frozen=True)
class MatchCatalogEntry:
    match_key: str
    match_id: str
    map_name: str
    team_a: str
    team_b: str
    event: str
    date: str
    bundle_path: str
    has_local_bundle: bool
    source_profile_ids: tuple[str, ...]

    @property
    def map_label(self) -> str:
        return self.map_name.replace("de_", "").title()

    @property
    def search_blob(self) -> str:
        return " ".join((
            self.match_id,
            self.map_name,
            self.map_label,
            self.team_a,
            self.team_b,
            self.event,
            self.date,
        )).casefold()


def _resolve_bundle(manifest_path: Path, raw_bundle: str) -> Path | None:
    if not raw_bundle:
        return None
    candidate = Path(raw_bundle.replace("\\", "/"))
    if not candidate.is_absolute():
        candidate = (manifest_path.parent / candidate).resolve()
    return candidate if candidate.is_dir() else None


def _clean_date(value: object) -> str:
    text = str(value or "").strip()
    if text.casefold() in {"", "nan", "nat", "none", "unknown"}:
        return ""
    return text


def build_match_catalog(profiles: tuple[ResearchProfile, ...]) -> tuple[MatchCatalogEntry, ...]:
    """Return deduplicated matches across *profiles*, newest and playable first."""
    buckets: dict[tuple[str, str], dict[str, object]] = {}
    for profile in profiles:
        try:
            raw = json.loads(profile.manifest_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError, TypeError):
            continue
        matches = raw.get("matches", [])
        if not isinstance(matches, list):
            continue
        for entry in matches:
            if not isinstance(entry, dict):
                continue
            match_id = str(entry.get("id", "")).strip()
            opponent = str(entry.get("opponent", "")).strip()
            if not match_id:
                continue
            event = str(entry.get("event", "")).strip() or profile.season
            date = _clean_date(entry.get("date"))
            raw_bundle = str(entry.get("bundle", "")).strip()
            bundle = _resolve_bundle(profile.manifest_path, raw_bundle)
            team_pair = tuple(
                sorted(
                    (profile.team, opponent) if opponent else (profile.team,),
                    key=canonical_team_key,
                )
            )
            team_a = team_pair[0]
            team_b = team_pair[1] if len(team_pair) > 1 else ""
            # Deduplicate identical real matches appearing in both teams' series.
            dedup_key = (
                (str(bundle).casefold() if bundle else f"{canonical_team_key(team_a)}|{canonical_team_key(team_b)}|{date}|{event.casefold()}"),
                profile.map_name.casefold(),
            )
            existing = buckets.get(dedup_key)
            if existing is None:
                buckets[dedup_key] = {
                    "match_id": match_id,
                    "map_name": profile.map_name,
                    "team_a": team_a,
                    "team_b": team_b,
                    "event": event,
                    "date": date,
                    "bundle_path": str(bundle) if bundle else "",
                    "has_local_bundle": bundle is not None,
                    "source_profile_ids": [profile.profile_id],
                }
            else:
                pids: list[str] = existing["source_profile_ids"]  # type: ignore[assignment]
                if profile.profile_id not in pids:
                    pids.append(profile.profile_id)
                if not existing["date"] and date:
                    existing["date"] = date
                if not existing["has_local_bundle"] and bundle is not None:
                    existing["bundle_path"] = str(bundle)
                    existing["has_local_bundle"] = True

    entries = [
        MatchCatalogEntry(
            match_key=f"{meta['match_id']}|{meta['map_name']}",
            match_id=str(meta["match_id"]),
            map_name=str(meta["map_name"]),
            team_a=str(meta["team_a"]),
            team_b=str(meta["team_b"]),
            event=str(meta["event"]),
            date=str(meta["date"]),
            bundle_path=str(meta["bundle_path"]),
            has_local_bundle=bool(meta["has_local_bundle"]),
            source_profile_ids=tuple(sorted(meta["source_profile_ids"])),  # type: ignore[arg-type]
        )
        for meta in buckets.values()
    ]
    return tuple(
        sorted(
            entries,
            key=lambda item: (
                not item.has_local_bundle,
                "" if item.date else "z",
                item.date,
                item.map_name.lower(),
                item.team_a.lower(),
            ),
            reverse=False,
        )
    )


def filter_match_catalog(
    entries: tuple[MatchCatalogEntry, ...],
    *,
    query: str = "",
    map_name: str = "all",
    team: str = "all",
    playable_only: bool = True,
) -> list[MatchCatalogEntry]:
    """Filter flat catalog entries using language-neutral sentinels."""
    tokens = [tok for tok in query.casefold().split() if tok]
    wanted_map = map_name.casefold()
    wanted_team = canonical_team_key(team)
    result: list[MatchCatalogEntry] = []
    for entry in entries:
        if playable_only and not entry.has_local_bundle:
            continue
        if map_name not in {"", "all", "__all__"} and entry.map_name.casefold() != wanted_map:
            continue
        if team not in {"", "all", "__all__"}:
            if wanted_team not in {canonical_team_key(entry.team_a), canonical_team_key(entry.team_b)}:
                continue
        if tokens and not all(tok in entry.search_blob for tok in tokens):
            continue
        result.append(entry)
    return result


def filter_profiles(
    profiles: list[dict[str, str | int]],
    *,
    map_name: str = "__all__",
    team: str = "__all__",
    tier: str = "__all__",
    query: str = "",
) -> list[dict[str, str | int]]:
    """Filter and sort team-map research profiles for fast selector discovery."""
    tokens = [tok for tok in query.casefold().split() if tok]
    wanted_team = canonical_team_key(team)
    tier_rank = {"standard": 0, "exploratory": 1, "insufficient": 2}
    matched: list[dict[str, str | int]] = []
    for profile in profiles:
        if map_name not in {"", "all", "__all__"} and str(profile["map"]).casefold() != map_name.casefold():
            continue
        if team not in {"", "all", "__all__"} and canonical_team_key(profile["team"]) != wanted_team:
            continue
        if tier not in {"", "all", "__all__"} and str(profile.get("coverage_tier", "")) != tier:
            continue
        if tokens:
            blob = f"{profile['team']} {profile['map']} {profile['season']} {profile['id']}".casefold()
            if not all(tok in blob for tok in tokens):
                continue
        matched.append(profile)
    return sorted(
        matched,
        key=lambda item: (
            tier_rank.get(str(item.get("coverage_tier", "")), 9),
            -int(item.get("match_count", 0)),
            -int(item.get("eligible_samples", 0)),
            str(item["team"]).casefold(),
            str(item["map"]).casefold(),
        ),
    )
