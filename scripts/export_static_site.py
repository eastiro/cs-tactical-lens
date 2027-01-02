"""Export a self-contained static data bundle for GitHub Pages deployment.

Copies the precomputed dust2 index JSONs, radar PNG, bundled tell-visual maps
for every (team, target), and a curated set of compact 4 Hz evidence replays.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
import time
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from api import dust2_service, service  # noqa: E402


def _team_slug(team: str) -> str:
    if team == "__ALL__":
        return "all"
    s = re.sub(r"[^a-z0-9]+", "-", team.lower()).strip("-")
    return s or "team"


def _round_visual(tv: dict[str, Any]) -> dict[str, Any]:
    out = dict(tv)
    out["tp_points"] = [
        {**p, "x": round(p["x"], 1), "y": round(p["y"], 1)} for p in tv.get("tp_points", [])
    ]
    out["fp_points"] = [
        {**p, "x": round(p["x"], 1), "y": round(p["y"], 1)} for p in tv.get("fp_points", [])
    ]
    out["tp_arcs"] = [
        {
            **a,
            "fromX": round(a["fromX"], 1),
            "fromY": round(a["fromY"], 1),
            "x": round(a["x"], 1),
            "y": round(a["y"], 1),
        }
        for a in tv.get("tp_arcs", [])
    ]
    out["fp_arcs"] = [
        {
            **a,
            "fromX": round(a["fromX"], 1),
            "fromY": round(a["fromY"], 1),
            "x": round(a["x"], 1),
            "y": round(a["y"], 1),
        }
        for a in tv.get("fp_arcs", [])
    ]
    out["anchors"] = [
        {**a, "x": round(a["x"], 1), "y": round(a["y"], 1)} for a in tv.get("anchors", [])
    ]
    return out


def _compact_replay(rep: dict[str, Any]) -> dict[str, Any]:
    players = []
    for p in rep.get("players", []):
        # [t(0.1s), x(int), y(int), hp(int)] cuts JSON size ~45% with zero radar loss
        cpath = [[round(pt[0], 1), round(pt[1]), round(pt[2]), pt[3]] for pt in p["path"]]
        players.append({**p, "path": cpath})
    utilities = []
    for u in rep.get("utilities", []):
        cpath = [[round(pt[0], 1), round(pt[1]), round(pt[2])] for pt in u.get("path", [])]
        utilities.append(
            {
                **u,
                "t": round(u["t"], 1),
                "land": round(u["land"], 1),
                "end": round(u["end"], 1) if u.get("end") is not None else None,
                "fromX": round(u["fromX"]),
                "fromY": round(u["fromY"]),
                "x": round(u["x"]),
                "y": round(u["y"]),
                "path": cpath,
            }
        )
    kills = [
        {**k, "t": round(k["t"], 1), "x": round(k["x"]), "y": round(k["y"])}
        for k in rep.get("kills", [])
    ]
    return {
        **rep,
        "players": players,
        "utilities": utilities,
        "kills": kills,
    }


def _collect_featured_replays(pkgs: dict[str, Any], tells: dict[str, Any]) -> list[tuple[str, int]]:
    picked: dict[tuple[str, int], None] = {}

    def add(mk: str, rd: int) -> None:
        picked[(mk, int(rd))] = None

    # 1. Execute archetypes (__ALL__): top 4 examples + top 1 example per variant
    for pkg in pkgs.get("__ALL__", []):
        exs = pkg.get("examples", [])
        for ex in exs[:4]:
            add(ex["match_key"], ex["round"])
        seen_vars: set[str] = set()
        for ex in exs:
            vid = ex.get("variant_id", "")
            if vid and vid not in seen_vars:
                seen_vars.add(vid)
                add(ex["match_key"], ex["round"])

    # 2. Early tells (__ALL__): top 2 TP + top 2 FP for top 14 tells on SITE_A/SITE_B
    for tgt, bucket in tells.get("targets", {}).items():
        rows = bucket.get("tells", [])
        if tgt in ("SITE_A", "SITE_B"):
            # Include both lift-sorted and non-default A:B skewed rows
            non_def = [r for r in rows if not r.get("is_routine_default")]
            for r in non_def[:14] + rows[:6]:
                for ex in r.get("hit_examples", [])[:2]:
                    add(ex["match_key"], ex["round"])
                for ex in r.get("fp_examples", [])[:2]:
                    add(ex["match_key"], ex["round"])
        else:
            for r in rows[:6]:
                for ex in r.get("hit_examples", [])[:1]:
                    add(ex["match_key"], ex["round"])
                for ex in r.get("fp_examples", [])[:1]:
                    add(ex["match_key"], ex["round"])

    # 3. Also seed 1 TP replay for the #1 tell of each unlocked team on SITE_A / SITE_B
    for _team, tbucket in tells.get("teams", {}).items():
        for tgt in ("SITE_A", "SITE_B"):
            rows = tbucket.get("targets", {}).get(tgt, {}).get("tells", [])
            non_def = [r for r in rows if not r.get("is_routine_default")]
            if non_def:
                for ex in non_def[0].get("hit_examples", [])[:1]:
                    add(ex["match_key"], ex["round"])

    return list(picked.keys())


def export_static(out_dir: Path, include_team_visuals: bool = True) -> None:
    t0 = time.perf_counter()
    if out_dir.exists():
        shutil.rmtree(out_dir)
    sd_dir = out_dir / "static-data"
    tv_dir = sd_dir / "tell_visuals"
    rp_dir = sd_dir / "replays"
    maps_dir = out_dir / "maps"
    tv_dir.mkdir(parents=True, exist_ok=True)
    rp_dir.mkdir(parents=True, exist_ok=True)
    maps_dir.mkdir(parents=True, exist_ok=True)

    # Radar PNG
    radar_src = service.get_radar_path("de_dust2")
    shutil.copy2(radar_src, maps_dir / "de_dust2.png")

    # Precomputed index JSONs
    for fname in ("summary.json", "packages.json", "tells.json"):
        shutil.copy2(dust2_service.INDEX_DIR / fname, sd_dir / fname)

    pkgs = dust2_service.get_packages()
    tells = dust2_service.get_tells()

    # Tell visual bundles: one file per (team, target)
    team_keys = ["__ALL__"] + (sorted(tells.get("teams", {}).keys()) if include_team_visuals else [])
    tv_files = 0
    tv_bytes = 0
    for team in team_keys:
        bucket = tells if team == "__ALL__" else tells["teams"][team]
        slug = _team_slug(team)
        for tgt, tdata in bucket.get("targets", {}).items():
            bundle: dict[str, Any] = {}
            for row in tdata.get("tells", []):
                feat = row["feature"]
                vis = dust2_service.get_tell_visual(target=tgt, feature=feat, team=team)
                bundle[feat] = _round_visual(vis)
            payload = json.dumps(bundle, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
            (tv_dir / f"{slug}__{tgt}.json").write_bytes(payload)
            tv_files += 1
            tv_bytes += len(payload)

    # Curated featured replays
    replay_refs = _collect_featured_replays(pkgs, tells)
    manifest: list[str] = []
    rp_bytes = 0
    for mk, rd in replay_refs:
        try:
            rep = dust2_service.get_round_replay(mk, rd, lang="zh")
        except KeyError:
            continue
        rid = f"{mk}__r{rd}"
        payload = json.dumps(
            _compact_replay(rep), ensure_ascii=False, separators=(",", ":")
        ).encode("utf-8")
        (rp_dir / f"{rid}.json").write_bytes(payload)
        manifest.append(rid)
        rp_bytes += len(payload)

    (sd_dir / "replays_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, separators=(",", ":")), encoding="utf-8"
    )
    (out_dir / ".nojekyll").write_text("", encoding="utf-8")

    total_bytes = sum(f.stat().st_size for f in out_dir.rglob("*") if f.is_file())
    elapsed = time.perf_counter() - t0
    print(f"Exported static site data to {out_dir} in {elapsed:.1f}s")
    print(f"  tell_visuals: {tv_files} bundles ({tv_bytes / 1e6:.2f} MB raw)")
    print(f"  replays:      {len(manifest)} rounds ({rp_bytes / 1e6:.2f} MB raw)")
    print(f"  total output: {total_bytes / 1e6:.2f} MB")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=ROOT_DIR / "build" / "pages_static",
    )
    parser.add_argument("--all-only", action="store_true")
    args = parser.parse_args()
    export_static(args.out_dir, include_team_visuals=not args.all_only)


if __name__ == "__main__":
    main()
