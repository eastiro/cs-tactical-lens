"""Compare two UI snapshots and report any rendered-text difference.

Chinese mode must stay byte-identical through the bilingual refactor; this is the
check that proves it.  English mode is compared with ``--allow-changes`` so the
translation work can publish its own baseline instead.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path


def load(path: str) -> dict[str, list[dict[str, str]]]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def compare(before: dict, after: dict, *, verbose: bool = True) -> list[str]:
    problems: list[str] = []
    for screen in sorted(set(before) | set(after)):
        old_rows = before.get(screen, [])
        new_rows = after.get(screen, [])
        if len(old_rows) != len(new_rows):
            problems.append(f"{screen}: element count {len(old_rows)} -> {len(new_rows)}")
            continue
        for old, new in zip(old_rows, new_rows):
            for field in ("kind", "value", "body"):
                if old.get(field) != new.get(field):
                    problems.append(
                        f"{screen}/{old['kind']}[{old['index']}].{field}\n"
                        f"   before: {old.get(field)!r}\n"
                        f"   after : {new.get(field)!r}"
                    )
    if verbose:
        if problems:
            for item in problems:
                print(item)
        else:
            print("identical")
    return problems


if __name__ == "__main__":
    before = load(sys.argv[1])
    after = load(sys.argv[2])
    raise SystemExit(1 if compare(before, after) else 0)
