"""Build the precomputed de_dust2 execute-fingerprint and early-tell index."""

from __future__ import annotations

import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.dust2_executes.engine import build_index  # noqa: E402

COMPACT_DIR = ROOT / "data" / "dust2_compact"
OUT_DIR = ROOT / "data" / "dust2_index"


def main() -> None:
    t0 = time.perf_counter()
    summary = build_index(COMPACT_DIR, OUT_DIR)
    dt = time.perf_counter() - t0
    sizes = {p.name: p.stat().st_size for p in OUT_DIR.glob("*.json")}
    print(
        f"Built dust2_index in {dt:.2f}s | matches={summary['match_count']} | "
        f"rounds={summary['round_count']} | execs={summary['execute_burst_count']} "
        f"(committed={summary['committed_execute_count']}) | defaults={summary['mid_default_count']}"
    )
    for k, v in sorted(sizes.items()):
        print(f"  {k}: {v/1024:.1f} KB")
    print("Families:")
    for f in summary["families"]:
        print(f"  {f['id']:12s} {f['zh']:14s} total={f['count']:4d} committed={f['committed_count']:4d}")


if __name__ == "__main__":
    main()
