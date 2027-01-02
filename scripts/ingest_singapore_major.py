"""Download Malekbennabi3/CS2_MAJOR Singapour2026.rar, extract de_dust2 demos,
convert to 4 Hz Zstd Parquet under data/dust2_compact/, and delete raw files.

Safe & resumable:
- Uses curl.exe -C - so interrupted 19.24 GB downloads resume cleanly.
- If bsdtar cannot list/extract RAR5 solid archives, keeps the .rar and exits clearly
  so 7-Zip/UnRAR can extract it without re-downloading.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.ingest_dust2_corpus import (  # noqa: E402
    TMP_DIR,
    _remap_team_names,
    canon_team,
    load_manifest,
    match_dedup_key,
    save_manifest,
    slugify,
    write_compact_match,
)
from src.awpy_adapter import load_awpy_demo  # noqa: E402

RAR_URL = "https://huggingface.co/datasets/Malekbennabi3/CS2_MAJOR/resolve/main/Singapour2026.rar"
RAR_PATH = TMP_DIR / "Singapour2026.rar"
EXTRACT_DIR = TMP_DIR / "singapore_extract"
EVENT_NAME = "PGL Major Singapore 2026"


def _find_extractor() -> tuple[str, str]:
    for cand in (
        r"C:\Program Files\7-Zip\7z.exe",
        r"C:\Program Files (x86)\7-Zip\7z.exe",
        shutil.which("7z") or "",
    ):
        if cand and Path(cand).is_file():
            return ("7z", cand)
    for cand in (
        r"C:\Program Files\WinRAR\UnRAR.exe",
        shutil.which("unrar") or "",
    ):
        if cand and Path(cand).is_file():
            return ("unrar", cand)
    return ("tar", shutil.which("tar.exe") or shutil.which("tar") or "tar")


def _download_rar() -> None:
    TMP_DIR.mkdir(parents=True, exist_ok=True)
    # Use curl.exe with resume support (-C -) and HTTP redirects (-L)
    if RAR_PATH.is_file() and RAR_PATH.stat().st_size >= 19_239_582_674:
        print(f"RAR already complete: {RAR_PATH} ({RAR_PATH.stat().st_size/1e9:.2f} GB)", flush=True)
        return
    print(f"Downloading {RAR_URL} -> {RAR_PATH} (auto-resumable)...", flush=True)
    expected = 19_239_582_674
    cmd = ["curl.exe", "-L", "-C", "-", "--speed-limit", "50000", "--speed-time", "25", "--retry", "5", "--retry-delay", "5", "-o", str(RAR_PATH), RAR_URL]
    for attempt in range(1, 31):
        res = subprocess.run(cmd)
        cur_sz = RAR_PATH.stat().st_size if RAR_PATH.is_file() else 0
        if res.returncode == 0 and cur_sz >= expected:
            break
        if res.returncode in (18, 28, 33, 52, 55, 56):
            print(f"  transient curl exit {res.returncode} at {cur_sz/1e9:.2f} GB — resuming (attempt {attempt}/30)...", flush=True)
            continue
        raise RuntimeError(f"curl download failed with exit code {res.returncode} at {cur_sz/1e9:.2f} GB")
    print(f"Download finished: {RAR_PATH.stat().st_size/1e9:.2f} GB", flush=True)


def _list_archive(kind: str, exe: str) -> list[str]:
    if kind == "7z":
        res = subprocess.run([exe, "l", "-ba", "-slt", str(RAR_PATH)], capture_output=True, text=True, encoding="utf-8", errors="replace")
        if res.returncode != 0:
            raise RuntimeError(f"7z list failed: {res.stderr[:400]}")
        return [line[7:].strip() for line in res.stdout.splitlines() if line.startswith("Path = ")]
    if kind == "unrar":
        res = subprocess.run([exe, "lb", str(RAR_PATH)], capture_output=True, text=True, encoding="utf-8", errors="replace")
        if res.returncode != 0:
            raise RuntimeError(f"unrar list failed: {res.stderr[:400]}")
        return [ln.strip() for ln in res.stdout.splitlines() if ln.strip()]
    res = subprocess.run([exe, "-tf", str(RAR_PATH)], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if res.returncode != 0:
        raise RuntimeError(f"bsdtar list failed (may need 7-Zip for RAR5): {res.stderr[:400]}")
    return [ln.strip() for ln in res.stdout.splitlines() if ln.strip()]


def _extract_entries(kind: str, exe: str, entries: list[str]) -> None:
    EXTRACT_DIR.mkdir(parents=True, exist_ok=True)
    if kind == "7z":
        cmd = [exe, "x", "-y", f"-o{EXTRACT_DIR}", str(RAR_PATH), *entries]
    elif kind == "unrar":
        cmd = [exe, "x", "-y", str(RAR_PATH), *entries, f"{EXTRACT_DIR}\\"]
    else:
        cmd = [exe, "-xf", str(RAR_PATH), "-C", str(EXTRACT_DIR), *entries]
    res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if res.returncode != 0:
        raise RuntimeError(f"{kind} extract failed: {res.stderr[:500]}")


def _guess_teams_from_path(rel_path: str) -> tuple[str, str]:
    m = re.search(r"([a-z0-9.-]+)-vs-([a-z0-9.-]+?)(?:-m\d+|-dust2|-map\d+|-bo\d+|-pgl|\.)", rel_path.lower())
    if not m:
        return ("", "")
    return (canon_team(m.group(1).replace("-", " ")), canon_team(m.group(2).replace("-", " ")))


def main() -> None:
    _download_rar()
    kind, exe = _find_extractor()
    print(f"Using extractor: {kind} ({exe})", flush=True)
    all_entries = _list_archive(kind, exe)
    print(f"Archive contains {len(all_entries)} entries.", flush=True)
    dust2_entries = [e for e in all_entries if "dust2" in e.lower() and e.lower().endswith(".dem")]
    print(f"Found {len(dust2_entries)} de_dust2 .dem entries:", flush=True)
    for e in dust2_entries:
        print(" ", e, flush=True)
    if not dust2_entries:
        # Check if nested .rar/.zip inside
        print("No direct *dust2*.dem names found — sample entries:", all_entries[:30], flush=True)
        return

    manifest = load_manifest()
    known_dedup = {
        match_dedup_key(v["event"], v["team_a"], v["team_b"], v["rounds"]): k
        for k, v in manifest["matches"].items()
    }
    added_keys: list[str] = []
    skipped_keys: list[str] = []

    # Extract dust2 .dem files in batches of 1 (keep peak disk usage small)
    for idx, entry in enumerate(dust2_entries, 1):
        print(f"[{idx}/{len(dust2_entries)}] Extracting {entry} ...", flush=True)
        if EXTRACT_DIR.is_dir():
            shutil.rmtree(EXTRACT_DIR, ignore_errors=True)
        try:
            _extract_entries(kind, exe, [entry])
            dem_files = list(EXTRACT_DIR.rglob("*.dem"))
            if not dem_files:
                print(f"  WARN: no .dem extracted for {entry}", flush=True)
                continue
            dem_p = dem_files[0]
            data = load_awpy_demo(dem_p)
            if data.map_name != "de_dust2":
                print(f"  SKIP non-dust2 map_name={data.map_name}", flush=True)
                continue
            exp_a, exp_b = _guess_teams_from_path(entry)
            ta, tb = _remap_team_names(data, exp_a, exp_b)
            dk = match_dedup_key(EVENT_NAME, ta, tb, len(data.rounds))
            if dk in known_dedup:
                print(f"  SKIP duplicate: {dk}", flush=True)
                skipped_keys.append(dk)
                continue
            t1, t2 = sorted([slugify(ta), slugify(tb)])
            stem_id = slugify(Path(entry).stem)[-20:]
            mk = f"pgl-major-singapore-2026__{t1}-vs-{t2}__{stem_id}"
            m_meta = write_compact_match(
                match_key=mk,
                event=EVENT_NAME,
                team_a=ta,
                team_b=tb,
                match_date="2026-11",
                hltv_match_id="",
                source=f"hf:Malekbennabi3/CS2_MAJOR:Singapour2026.rar:{entry}",
                rounds=data.rounds,
                positions=data.positions,
                grenades=data.grenades,
                kills=data.kills,
                bomb_events=data.bomb_events,
                damages=data.damages,
                economy=data.economy_snapshots,
            )
            manifest["matches"][mk] = m_meta
            known_dedup[dk] = mk
            save_manifest(manifest)
            added_keys.append(mk)
            print(f"  -> SAVED {mk} | {ta} vs {tb} | {m_meta['rounds']}r | {m_meta['grenades']}g | {m_meta['size_bytes']/1e6:.2f}MB", flush=True)
        except Exception as exc:
            print(f"  ERROR on {entry}: {exc}", flush=True)
        finally:
            if EXTRACT_DIR.is_dir():
                shutil.rmtree(EXTRACT_DIR, ignore_errors=True)

    summary_out: dict[str, Any] = {
        "event": EVENT_NAME,
        "dust2_entries_found": len(dust2_entries),
        "added_count": len(added_keys),
        "added_keys": added_keys,
        "skipped_duplicates": skipped_keys,
    }
    report_p = ROOT / "data" / "dust2_compact" / "singapore_ingest_report.json"
    report_p.write_text(json.dumps(summary_out, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\n=== Singapore Major ingest complete ===", flush=True)
    print(json.dumps(summary_out, ensure_ascii=False, indent=2), flush=True)

    # Delete the 19.24 GB archive only if at least 1 match succeeded (safety guard)
    if added_keys and RAR_PATH.is_file():
        RAR_PATH.unlink()
        print(f"Deleted raw archive {RAR_PATH} to reclaim disk space.", flush=True)


if __name__ == "__main__":
    main()
