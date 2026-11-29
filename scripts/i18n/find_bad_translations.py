"""List every live ``t()`` key whose translation placeholder count differs.

Run from the project root:

    python scripts/i18n/find_bad_translations.py

A mismatch means ``str.format`` would either raise or put the wrong value in the
wrong slot, so this is the fast check after editing the catalog.
"""

from __future__ import annotations

import ast
import re
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))

from src.i18n_catalog import ENGLISH_CATALOG  # noqa: E402

PLACEHOLDER = re.compile(r"(?<!\{)\{\}(?!\})")


def main() -> int:
    tree = ast.parse((PROJECT_ROOT / "app.py").read_text(encoding="utf-8"))
    live: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "t":
            for arg in node.args[:1]:
                if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                    live.add(arg.value)

    bad = [
        (source, ENGLISH_CATALOG[source])
        for source in sorted(live)
        if source in ENGLISH_CATALOG
        and len(PLACEHOLDER.findall(source)) != len(PLACEHOLDER.findall(ENGLISH_CATALOG[source]))
    ]
    print(f"live t() keys: {len(live)}")
    print(f"placeholder mismatches: {len(bad)}")
    for source, translation in bad:
        print(f"  src ({len(PLACEHOLDER.findall(source))}): {source!r}")
        print(f"  en  ({len(PLACEHOLDER.findall(translation))}): {translation!r}")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
