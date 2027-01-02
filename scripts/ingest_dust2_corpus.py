"""Ingest Tier-1 LAN de_dust2 matches into a compact Parquet store.

Modes:
  1. local: Convert deduplicated local bundles under data/processed/ into
            4 Hz Parquet tables under data/dust2_compact/.
  2. fetch: Stream-download missing de_dust2 .dem files one-by-one from
            public Hugging Face archives (cs2povarchive/cs2-demos and
            blanchon/opencs2_dataset_demo), parse via Awpy, write compact
            Parquet, and delete each raw .dem immediately afterwards.
  3. status: Summarize manifest counts and per-team coverage.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import traceback
import urllib.request
from pathlib import Path
from typing import Any

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.awpy_adapter import TICKRATE, load_awpy_demo  # noqa: E402
from src.schema import MatchData  # noqa: E402

PROCESSED_DIR = ROOT / "data" / "processed"
OUT_DIR = ROOT / "data" / "dust2_compact"
TMP_DIR = ROOT / "data" / "_tmp_demos"
MANIFEST_PATH = OUT_DIR / "manifest.json"

POS_STEP_SECONDS = 0.25  # 4 Hz compact trajectory (UI interpolates smoothly)
POS_STEP_TICKS = int(TICKRATE * POS_STEP_SECONDS)

TEAM_ALIASES = {
    "team falcons": "Falcons",
    "falcons": "Falcons",
    "team spirit": "Spirit",
    "spirit": "Spirit",
    "team vitality": "Vitality",
    "vitality": "Vitality",
    "team liquid": "Liquid",
    "liquid": "Liquid",
    "g2 esports": "G2",
    "g2": "G2",
    "betboom team": "BetBoom",
    "bb team": "BetBoom",
    "betboom": "BetBoom",
    "natus vincere": "Natus Vincere",
    "navi": "Natus Vincere",
    "furia esports": "FURIA",
    "furia": "FURIA",
    "mouz": "MOUZ",
    "mouz esports": "MOUZ",
    "the mongolz": "The MongolZ",
    "themongolz": "The MongolZ",
    "ninjas in pyjamas": "NIP",
    "nip": "NIP",
    "bc.game": "BC.Game",
    "bcgame": "BC.Game",
    "bc.game esports": "BC.Game",
    "pain gaming": "paiN",
    "pain": "paiN",
    "big": "BIG",
    "b8": "B8",
    "9z": "9z",
    "9z team": "9z",
    "fut": "FUT",
    "fut esports": "FUT",
    "m80": "M80",
    "mibr": "MIBR",
    "tyloo": "TYLOO",
    "nrg": "NRG",
    "legacy": "Legacy",
    "monte": "Monte",
    "aurora": "Aurora",
    "aurora gaming": "Aurora",
    "parivision": "PARIVISION",
    "flyquest": "FlyQuest",
    "3dmax": "3DMAX",
    "gamerlegion": "GamerLegion",
    "heroic": "HEROIC",
    "lynn vision": "Lynn Vision",
    "astralis": "Astralis",
    "wildcard": "Wildcard",
    "fokus": "FOKUS",
    "eyeballers": "EYEBALLERS",
    "hotu": "HOTU",
    "inner circle": "Inner Circle",
    "voca": "Voca",
    "gaimin gladiators": "Gaimin Gladiators",
    "thunder downunder": "Thunder Downunder",
    "flc": "Falcons",
    "bcg": "BC.Game",
    "spt": "Spirit",
    "vit": "Vitality",
    "prv": "PARIVISION",
    "mgl": "The MongolZ",
    "bb": "BetBoom",
    "liq": "Liquid",
    "lv": "Lynn Vision",
    "fq": "FlyQuest",
    "td": "Thunder Downunder",
    "ic": "Inner Circle",
    "eb": "EYEBALLERS",
    "fks": "FOKUS",
    "gg": "Gaimin Gladiators",
    "ast": "Astralis",
    "leg": "Legacy",
    "fur": "FURIA",
    "aur": "Aurora",
    "wc": "Wildcard",
    "sharks": "Sharks",
}


def _remap_team_names(data: MatchData, expected_a: str, expected_b: str) -> tuple[str, str]:
    """Align raw in-demo clan tags (e.g. 'FLC', 'BCG') onto canonical full names."""
    raw_a = canon_team(data.team_a)
    raw_b = canon_team(data.team_b)
    exp_a = canon_team(expected_a) if expected_a else ""
    exp_b = canon_team(expected_b) if expected_b else ""
    if not exp_a or not exp_b:
        return raw_a, raw_b
    # If already matching canonical full names, keep directly.
    if {raw_a, raw_b} == {exp_a, exp_b}:
        return raw_a, raw_b

    def _score(raw: str, exp: str) -> float:
        r = re.sub(r"[^a-z0-9]", "", raw.lower())
        e = re.sub(r"[^a-z0-9]", "", exp.lower())
        if not r or not e:
            return 0.0
        if r == e:
            return 10.0
        if e.startswith(r) or r.startswith(e):
            return 5.0
        # Subsequence score (matches 'flc' -> 'falcons', 'bcg' -> 'bcgame', 'prv' -> 'parivision')
        it = iter(e)
        if all(ch in it for ch in r):
            return 3.0 + len(r) / len(e)
        return sum(1.0 for ch in set(r) if ch in set(e)) / max(1, len(set(r)))

    direct = _score(raw_a, exp_a) + _score(raw_b, exp_b)
    swapped = _score(raw_a, exp_b) + _score(raw_b, exp_a)
    mapping = {data.team_a: exp_a, data.team_b: exp_b} if direct >= swapped else {data.team_a: exp_b, data.team_b: exp_a}
    canon_a, canon_b = mapping[data.team_a], mapping[data.team_b]

    for df, cols in (
        (data.rounds, ["winner"]),
        (data.positions, ["team"]),
        (data.grenades, ["team"]),
        (data.kills, ["attacker_team", "victim_team"]),
        (data.bomb_events, ["team"]),
        (data.damages, ["attacker_team", "victim_team"]),
        (data.economy_snapshots, ["team"]),
    ):
        if df is None or df.empty:
            continue
        for c in cols:
            if c in df.columns:
                df[c] = df[c].map(lambda v: mapping.get(v, canon_team(v)))
    return canon_a, canon_b


def canon_team(name: Any) -> str:
    raw = str(name or "").strip()
    if not raw or raw.lower() == "nan":
        return "Unknown"
    key = re.sub(r"\s+", " ", raw.lower()).strip()
    return TEAM_ALIASES.get(key, raw)


def slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def canon_event(raw: str) -> str:
    low = re.sub(r"\s+", " ", str(raw or "").lower()).strip()
    if "cologne major" in low:
        return "IEM Cologne Major 2026"
    if "singapore" in low and "major" in low:
        return "PGL Major Singapore 2026"
    if "astana" in low:
        return "PGL Astana 2026"
    if "rio" in low:
        return "IEM Rio 2026"
    if "bucharest" in low:
        return "PGL Bucharest 2026"
    if "asia championships" in low or "cac" in low:
        return "CS Asia Championships 2026"
    return str(raw or "").strip() or "Unknown Event"


def match_dedup_key(event: str, team_a: str, team_b: str, rounds_count: int) -> str:
    ev = slugify(canon_event(event))
    t1, t2 = sorted([slugify(canon_team(team_a)), slugify(canon_team(team_b))])
    return f"{ev}|{t1}|{t2}|{int(rounds_count)}"


def load_manifest() -> dict[str, Any]:
    if MANIFEST_PATH.is_file():
        return json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    return {"matches": {}}


def save_manifest(manifest: dict[str, Any]) -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    MANIFEST_PATH.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _downsample_positions(pos: pd.DataFrame) -> pd.DataFrame:
    if pos.empty:
        return pos
    df = pos.copy()
    df["team"] = df["team"].map(canon_team)
    df["side"] = df["side"].astype(str).str.upper()
    df["round"] = pd.to_numeric(df["round"], errors="coerce").fillna(0).astype("int16")
    df["seconds"] = pd.to_numeric(df["seconds"], errors="coerce").fillna(0.0).astype("float32")
    df["bin"] = (df["seconds"] / POS_STEP_SECONDS).round().astype("int32")
    df = df.sort_values(["round", "player", "seconds"])
    df = df.drop_duplicates(subset=["round", "player", "bin"], keep="first").drop(columns=["bin"])
    for col in ("x", "y"):
        df[col] = pd.to_numeric(df[col], errors="coerce").astype("float32")
    df["health"] = pd.to_numeric(df.get("health", 100), errors="coerce").fillna(0).clip(0, 100).astype("int16")
    df["area"] = df.get("area", "").fillna("").astype(str)
    if "tick" in df.columns:
        df["tick"] = pd.to_numeric(df["tick"], errors="coerce").fillna(0).astype("int32")
    keep = ["round", "player", "team", "side", "seconds", "x", "y", "area", "health"]
    if "tick" in df.columns:
        keep.append("tick")
    df = df[keep].reset_index(drop=True)
    for cat_col in ("player", "team", "side", "area"):
        df[cat_col] = df[cat_col].astype("category")
    return df


def _resolve_grenades(grenades: pd.DataFrame, raw_positions: pd.DataFrame) -> pd.DataFrame:
    if grenades.empty:
        return grenades
    df = grenades.copy()
    df["round"] = pd.to_numeric(df["round"], errors="coerce").fillna(0).astype("int16")
    df["team"] = df["team"].map(canon_team)
    # Build (round, player) -> side lookup using early round positions (<= 25s) or mode.
    side_map: dict[tuple[int, str], str] = {}
    if not raw_positions.empty:
        rp = raw_positions[["round", "player", "side"]].dropna()
        rp["round"] = rp["round"].astype(int)
        rp["player"] = rp["player"].astype(str)
        rp["side"] = rp["side"].astype(str).str.upper()
        for (rd, pl), grp in rp.groupby(["round", "player"], observed=True):
            side_map[(int(rd), str(pl))] = grp["side"].mode().iat[0]
    df["side"] = [
        side_map.get((int(r), str(p)), "")
        for r, p in zip(df["round"], df["thrower"].astype(str), strict=True)
    ]
    for col in ("seconds", "land_seconds", "effect_end_seconds", "x", "y", "throw_x", "throw_y"):
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce").astype("float32")
    if "trajectory" in df.columns:
        df["trajectory"] = df["trajectory"].fillna("[]").astype(str)
    df["grenade_type"] = df["grenade_type"].astype(str).str.lower()
    return df.reset_index(drop=True)


def _clean_rounds(rounds: pd.DataFrame) -> pd.DataFrame:
    df = rounds.copy()
    df["round"] = pd.to_numeric(df["round"], errors="coerce").astype("int16")
    df["winner"] = df["winner"].map(canon_team)
    df["winning_side"] = df["winning_side"].astype(str).str.lower()
    return df.reset_index(drop=True)


def _clean_kills(kills: pd.DataFrame) -> pd.DataFrame:
    if kills.empty:
        return kills
    df = kills.copy()
    df["round"] = pd.to_numeric(df["round"], errors="coerce").astype("int16")
    for col in ("attacker_team", "victim_team"):
        if col in df.columns:
            df[col] = df[col].map(canon_team)
    for col in ("x", "y", "victim_x", "victim_y", "seconds"):
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce").astype("float32")
    return df.reset_index(drop=True)


def _clean_bomb(bomb: pd.DataFrame) -> pd.DataFrame:
    if bomb.empty:
        return bomb
    df = bomb.copy()
    df["round"] = pd.to_numeric(df["round"], errors="coerce").astype("int16")
    if "team" in df.columns:
        df["team"] = df["team"].map(canon_team)
    for col in ("seconds", "x", "y"):
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce").astype("float32")
    return df.reset_index(drop=True)


def _clean_damages(dmg: pd.DataFrame) -> pd.DataFrame:
    if dmg.empty:
        return dmg
    df = dmg.copy()
    df["round"] = pd.to_numeric(df["round"], errors="coerce").astype("int16")
    for col in ("attacker_team", "victim_team"):
        if col in df.columns:
            df[col] = df[col].map(canon_team)
    for col in ("seconds", "x", "y", "damage_health", "damage_armor"):
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce").astype("float32")
    return df.reset_index(drop=True)


def _clean_economy(econ: pd.DataFrame) -> pd.DataFrame:
    if econ.empty:
        return econ
    df = econ.copy()
    df["round"] = pd.to_numeric(df["round"], errors="coerce").astype("int16")
    if "team" in df.columns:
        df["team"] = df["team"].map(canon_team)
    if "side" in df.columns:
        df["side"] = df["side"].astype(str).str.upper()
    return df.reset_index(drop=True)


def write_compact_match(
    *,
    match_key: str,
    event: str,
    team_a: str,
    team_b: str,
    match_date: str,
    hltv_match_id: str,
    source: str,
    rounds: pd.DataFrame,
    positions: pd.DataFrame,
    grenades: pd.DataFrame,
    kills: pd.DataFrame,
    bomb_events: pd.DataFrame,
    damages: pd.DataFrame,
    economy: pd.DataFrame,
) -> dict[str, Any]:
    dest = OUT_DIR / match_key
    dest.mkdir(parents=True, exist_ok=True)
    c_rounds = _clean_rounds(rounds)
    c_pos = _downsample_positions(positions)
    c_gren = _resolve_grenades(grenades, c_pos)
    c_kills = _clean_kills(kills)
    c_bomb = _clean_bomb(bomb_events)
    c_dmg = _clean_damages(damages)
    c_econ = _clean_economy(economy)

    for name, frame in (
        ("rounds", c_rounds),
        ("positions", c_pos),
        ("grenades", c_gren),
        ("kills", c_kills),
        ("bomb_events", c_bomb),
        ("damages", c_dmg),
        ("economy", c_econ),
    ):
        if frame is not None and not frame.empty:
            frame.to_parquet(dest / f"{name}.parquet", compression="zstd", index=False)

    last_r = c_rounds.iloc[-1] if not c_rounds.empty else None
    meta = {
        "match_key": match_key,
        "event": canon_event(event),
        "team_a": canon_team(team_a),
        "team_b": canon_team(team_b),
        "map_name": "de_dust2",
        "date": str(match_date or ""),
        "hltv_match_id": str(hltv_match_id or ""),
        "source": source,
        "rounds": int(len(c_rounds)),
        "grenades": int(len(c_gren)),
        "missing_side_grenades": int((c_gren["side"] == "").sum()) if not c_gren.empty else 0,
        "position_rows_4hz": int(len(c_pos)),
        "final_score": [
            int(last_r["team_a_score"]) if last_r is not None else 0,
            int(last_r["team_b_score"]) if last_r is not None else 0,
        ],
        "size_bytes": sum(f.stat().st_size for f in dest.iterdir() if f.is_file()),
    }
    (dest / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return meta


def ingest_local() -> None:
    manifest = load_manifest()
    known_dedup = {
        match_dedup_key(v["event"], v["team_a"], v["team_b"], v["rounds"]): k
        for k, v in manifest["matches"].items()
    }
    known_ids = {str(v.get("hltv_match_id")) for v in manifest["matches"].values() if v.get("hltv_match_id")}

    candidates: list[tuple[int, Path, dict[str, Any]]] = []
    for mp in sorted(PROCESSED_DIR.rglob("metadata.json")):
        if "iem-cologne-major-2026-stage3-playoffs-dust2" in mp.as_posix():
            continue
        meta = json.loads(mp.read_text(encoding="utf-8"))
        if meta.get("map_name") != "de_dust2":
            continue
        # Prefer corpus entries (have HLTV match_id) over standalone team bundles.
        prio = 0 if "iem-cologne-major-2026-corpus" in mp.as_posix() else 1
        candidates.append((prio, mp.parent, meta))
    candidates.sort(key=lambda x: (x[0], x[1].as_posix()))

    added = 0
    skipped = 0
    for _prio, bundle, meta in candidates:
        rounds_df = pd.read_csv(bundle / "rounds.csv")
        ta = canon_team(meta.get("team_a"))
        tb = canon_team(meta.get("team_b"))
        ev = canon_event(meta.get("event", ""))
        mid = str(meta.get("match_id") or "")
        dk = match_dedup_key(ev, ta, tb, len(rounds_df))
        if (mid and mid in known_ids) or dk in known_dedup:
            skipped += 1
            continue
        t1, t2 = sorted([slugify(ta), slugify(tb)])
        suffix = mid if mid else slugify(bundle.parent.name)[:24]
        mk = f"{slugify(ev)}__{t1}-vs-{t2}__{suffix}"
        if mk in manifest["matches"]:
            skipped += 1
            continue

        print(f"[local] reading {bundle.relative_to(PROCESSED_DIR).as_posix()} ...", flush=True)
        # Only load needed columns from positions.csv and immediately downsample in chunks to save RAM.
        chunks = []
        for ch in pd.read_csv(
            bundle / "positions.csv",
            usecols=["round", "player", "team", "side", "seconds", "x", "y", "area", "health", "tick"],
            chunksize=250_000,
        ):
            ch["bin"] = (ch["seconds"] / POS_STEP_SECONDS).round().astype("int32")
            chunks.append(ch.drop_duplicates(subset=["round", "player", "bin"], keep="first").drop(columns=["bin"]))
        pos_df = pd.concat(chunks, ignore_index=True)

        gren_df = pd.read_csv(bundle / "grenades.csv")
        kills_df = pd.read_csv(bundle / "kills.csv") if (bundle / "kills.csv").is_file() else pd.DataFrame()
        bomb_df = pd.read_csv(bundle / "bomb_events.csv") if (bundle / "bomb_events.csv").is_file() else pd.DataFrame()
        dmg_df = pd.read_csv(bundle / "damages.csv") if (bundle / "damages.csv").is_file() else pd.DataFrame()
        econ_df = (
            pd.read_csv(bundle / "economy_snapshots.csv")
            if (bundle / "economy_snapshots.csv").is_file()
            else pd.DataFrame()
        )
        m_meta = write_compact_match(
            match_key=mk,
            event=ev,
            team_a=ta,
            team_b=tb,
            match_date=str(meta.get("date") or ""),
            hltv_match_id=mid,
            source=f"local:{bundle.relative_to(PROCESSED_DIR).as_posix()}",
            rounds=rounds_df,
            positions=pos_df,
            grenades=gren_df,
            kills=kills_df,
            bomb_events=bomb_df,
            damages=dmg_df,
            economy=econ_df,
        )
        manifest["matches"][mk] = m_meta
        known_dedup[dk] = mk
        if mid:
            known_ids.add(mid)
        save_manifest(manifest)
        added += 1
        print(
            f"  -> {mk} | {m_meta['rounds']}r | {m_meta['grenades']}g "
            f"(no_side={m_meta['missing_side_grenades']}) | {m_meta['size_bytes']/1e6:.2f}MB",
            flush=True,
        )
    print(f"[local done] added={added}, skipped={skipped}, total={len(manifest['matches'])}", flush=True)


def _concat_match_parts(parts: list[MatchData]) -> MatchData:
    if len(parts) == 1:
        return parts[0]
    first = parts[0]
    r_list, p_list, g_list, k_list, b_list, d_list, e_list = [], [], [], [], [], [], []
    round_offset = 0
    for idx, part in enumerate(parts):
        if part.rounds.empty:
            continue
        r = part.rounds.copy()
        if idx > 0:
            # Skip any duplicate rounds that overlap with previous part end score
            max_prev = round_offset
            r["round"] = r["round"].astype(int) + max_prev
            shift = max_prev
        else:
            shift = 0
        r_list.append(r)
        for src, dst in (
            (part.positions, p_list),
            (part.grenades, g_list),
            (part.kills, k_list),
            (part.bomb_events, b_list),
            (part.damages, d_list),
            (part.economy_snapshots, e_list),
        ):
            if src is not None and not src.empty:
                tmp = src.copy()
                tmp["round"] = tmp["round"].astype(int) + shift
                dst.append(tmp)
        round_offset = int(r["round"].max())
    return MatchData(
        first.match_name,
        first.map_name,
        first.team_a,
        first.team_b,
        first.source,
        pd.concat(r_list, ignore_index=True),
        pd.concat(k_list, ignore_index=True) if k_list else pd.DataFrame(),
        pd.concat(p_list, ignore_index=True) if p_list else pd.DataFrame(),
        pd.concat(g_list, ignore_index=True) if g_list else pd.DataFrame(),
        metadata=first.metadata,
        damages=pd.concat(d_list, ignore_index=True) if d_list else pd.DataFrame(),
        bomb_events=pd.concat(b_list, ignore_index=True) if b_list else pd.DataFrame(),
        economy_snapshots=pd.concat(e_list, ignore_index=True) if e_list else pd.DataFrame(),
    )


def _download_hf_file(repo_id: str, filename: str, dest: Path) -> Path:
    from huggingface_hub import hf_hub_download

    dest.parent.mkdir(parents=True, exist_ok=True)
    local = hf_hub_download(
        repo_id=repo_id,
        filename=filename,
        repo_type="dataset",
        local_dir=str(dest.parent),
    )
    return Path(local)


def _cleanup_tmp_file(path: Path | None) -> None:
    if path is None:
        return
    try:
        if path.is_file():
            path.unlink()
    except OSError:
        pass
    # Also clean HuggingFace download cache stub inside TMP_DIR
    cache_dir = TMP_DIR / ".cache"
    if cache_dir.is_dir():
        import shutil
        shutil.rmtree(cache_dir, ignore_errors=True)


def _fetch_cs2povarchive(manifest: dict[str, Any], limit: int | None = None) -> int:
    url = "https://huggingface.co/api/datasets/cs2povarchive/cs2-demos"
    info = json.loads(urllib.request.urlopen(url, timeout=20).read().decode("utf-8"))
    groups: dict[str, list[str]] = {}
    for s in info.get("siblings", []):
        fn = s.get("rfilename", "")
        if "dust2" not in fn.lower() or not fn.endswith(".dem"):
            continue
        if not (fn.startswith("cac2026/") or fn.startswith("iem_cologne_major_2026/")):
            continue
        folder = fn.split("/")[1]
        groups.setdefault(folder, []).append(fn)

    known_ids = {str(v.get("hltv_match_id")) for v in manifest["matches"].values() if v.get("hltv_match_id")}
    known_dedup = {
        match_dedup_key(v["event"], v["team_a"], v["team_b"], v["rounds"]): k
        for k, v in manifest["matches"].items()
    }
    # Known local Cologne Dust2 bundles whose metadata lacks hltv_match_id (avoids re-downloading ~1.5GB).
    local_cologne_alias_ids = {"2394982", "2394991", "2395001"}
    added = 0
    for folder, files in sorted(groups.items()):
        if limit is not None and added >= limit:
            break
        files = sorted(files)
        m_id = folder.split("-")[0]
        event = "CS Asia Championships 2026" if files[0].startswith("cac2026/") else "IEM Cologne Major 2026"
        if m_id in known_ids or m_id in local_cologne_alias_ids:
            continue

        print(f"[pov fetch] {event} | {folder} ({len(files)} file(s)) ...", flush=True)
        dl_paths: list[Path] = []
        try:
            parts: list[MatchData] = []
            for fn in files:
                local_p = _download_hf_file("cs2povarchive/cs2-demos", fn, TMP_DIR / fn)
                dl_paths.append(local_p)
                print(f"  parsed download: {local_p.name} ({local_p.stat().st_size/1e6:.0f}MB)", flush=True)
                parts.append(load_awpy_demo(local_p))
            combined = _concat_match_parts(parts)
            if combined.map_name != "de_dust2":
                print(f"  SKIP non-dust2 map_name={combined.map_name}", flush=True)
                continue
            exp_a, exp_b = "", ""
            rest = folder[len(m_id) + 1 :]
            if "-vs-" in rest:
                ea, eb_raw = rest.split("-vs-", 1)
                eb = re.sub(r"-(iem-cologne-major.*|dust2.*)$", "", eb_raw)
                exp_a, exp_b = ea.replace("-", " "), eb.replace("-", " ")
            ta, tb = _remap_team_names(combined, exp_a, exp_b)
            dk = match_dedup_key(event, ta, tb, len(combined.rounds))
            if dk in known_dedup:
                print(f"  SKIP duplicate after parse: {dk}", flush=True)
                continue
            t1, t2 = sorted([slugify(ta), slugify(tb)])
            mk = f"{slugify(event)}__{t1}-vs-{t2}__{m_id}"
            m_meta = write_compact_match(
                match_key=mk,
                event=event,
                team_a=ta,
                team_b=tb,
                match_date="",
                hltv_match_id=m_id,
                source=f"hf:cs2povarchive/cs2-demos:{folder}",
                rounds=combined.rounds,
                positions=combined.positions,
                grenades=combined.grenades,
                kills=combined.kills,
                bomb_events=combined.bomb_events,
                damages=combined.damages,
                economy=combined.economy_snapshots,
            )
            manifest["matches"][mk] = m_meta
            known_dedup[dk] = mk
            known_ids.add(m_id)
            save_manifest(manifest)
            added += 1
            print(
                f"  -> SAVED {mk} | {m_meta['rounds']}r | {m_meta['grenades']}g | {m_meta['size_bytes']/1e6:.2f}MB",
                flush=True,
            )
        except Exception:
            print(f"  ERROR on {folder}:\n{traceback.format_exc()}", flush=True)
        finally:
            for p in dl_paths:
                _cleanup_tmp_file(p)
            # Clean empty subdirs in TMP_DIR
            if TMP_DIR.is_dir():
                import shutil
                shutil.rmtree(TMP_DIR, ignore_errors=True)
    return added


def _fetch_opencs2(manifest: dict[str, Any], limit: int | None = None) -> int:
    import duckdb

    con = duckdb.connect()
    con.execute("LOAD httpfs;")
    df = con.execute("""
        SELECT event, match_id, team1, team2, rounds_played, CAST(match_date AS VARCHAR) AS dt, file_name
        FROM 'hf://datasets/blanchon/opencs2_dataset_demo/data/*.parquet'
        WHERE map_name = 'de_dust2' AND event IN ('IEM Rio 2026', 'PGL Bucharest 2026')
        ORDER BY event, match_date
    """).df()

    known_ids = {str(v.get("hltv_match_id")) for v in manifest["matches"].values() if v.get("hltv_match_id")}
    known_dedup = {
        match_dedup_key(v["event"], v["team_a"], v["team_b"], v["rounds"]): k
        for k, v in manifest["matches"].items()
    }
    added = 0
    for row in df.itertuples(index=False):
        if limit is not None and added >= limit:
            break
        m_id = str(row.match_id)
        ev = canon_event(row.event)
        dk = match_dedup_key(ev, row.team1, row.team2, int(row.rounds_played))
        if m_id in known_ids or dk in known_dedup:
            continue
        fn = str(row.file_name)
        print(f"[opencs2 fetch] {ev} | {m_id} | {row.team1} vs {row.team2} ({row.rounds_played}r) ...", flush=True)
        local_p: Path | None = None
        try:
            local_p = _download_hf_file("blanchon/opencs2_dataset_demo", fn, TMP_DIR / fn)
            print(f"  downloaded: {local_p.name} ({local_p.stat().st_size/1e6:.0f}MB)", flush=True)
            data = load_awpy_demo(local_p)
            if data.map_name != "de_dust2":
                print(f"  SKIP non-dust2 map_name={data.map_name}", flush=True)
                continue
            ta, tb = _remap_team_names(data, str(row.team1), str(row.team2))
            dk2 = match_dedup_key(ev, ta, tb, len(data.rounds))
            if dk2 in known_dedup:
                print(f"  SKIP duplicate after parse: {dk2}", flush=True)
                continue
            t1, t2 = sorted([slugify(ta), slugify(tb)])
            mk = f"{slugify(ev)}__{t1}-vs-{t2}__{m_id}"
            m_meta = write_compact_match(
                match_key=mk,
                event=ev,
                team_a=ta,
                team_b=tb,
                match_date=str(row.dt)[:10],
                hltv_match_id=m_id,
                source=f"hf:blanchon/opencs2_dataset_demo:{fn}",
                rounds=data.rounds,
                positions=data.positions,
                grenades=data.grenades,
                kills=data.kills,
                bomb_events=data.bomb_events,
                damages=data.damages,
                economy=data.economy_snapshots,
            )
            manifest["matches"][mk] = m_meta
            known_dedup[dk2] = mk
            known_ids.add(m_id)
            save_manifest(manifest)
            added += 1
            print(
                f"  -> SAVED {mk} | {m_meta['rounds']}r | {m_meta['grenades']}g | {m_meta['size_bytes']/1e6:.2f}MB",
                flush=True,
            )
        except Exception:
            print(f"  ERROR on {m_id} ({fn}):\n{traceback.format_exc()}", flush=True)
        finally:
            _cleanup_tmp_file(local_p)
            if TMP_DIR.is_dir():
                import shutil
                shutil.rmtree(TMP_DIR, ignore_errors=True)
    return added


def print_status() -> None:
    manifest = load_manifest()
    ms = list(manifest["matches"].values())
    total_sz = sum(m.get("size_bytes", 0) for m in ms)
    total_r = sum(m.get("rounds", 0) for m in ms)
    total_g = sum(m.get("grenades", 0) for m in ms)
    by_ev: dict[str, int] = {}
    by_team: dict[str, int] = {}
    for m in ms:
        by_ev[m["event"]] = by_ev.get(m["event"], 0) + 1
        by_team[m["team_a"]] = by_team.get(m["team_a"], 0) + 1
        by_team[m["team_b"]] = by_team.get(m["team_b"], 0) + 1
    print(f"Total unique de_dust2 matches: {len(ms)} | rounds={total_r} | grenades={total_g} | disk={total_sz/1e6:.1f} MB")
    print("By event:", sorted(by_ev.items(), key=lambda x: -x[1]))
    print("Top teams:", sorted(by_team.items(), key=lambda x: -x[1])[:20])


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("cmd", choices=["local", "fetch", "status"])
    parser.add_argument("--source", choices=["all", "pov", "opencs2"], default="all")
    parser.add_argument("--limit", type=int, default=None)
    args = parser.parse_args()
    if args.cmd == "local":
        ingest_local()
        print_status()
    elif args.cmd == "fetch":
        manifest = load_manifest()
        if args.source in ("all", "pov"):
            _fetch_cs2povarchive(manifest, limit=args.limit)
        if args.source in ("all", "opencs2"):
            _fetch_opencs2(manifest, limit=args.limit)
        print_status()
    else:
        print_status()


if __name__ == "__main__":
    main()
