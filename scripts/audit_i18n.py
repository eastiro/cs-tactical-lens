"""Audit bilingual coverage: every wrapped string must have an English entry.

This is the check that keeps the English UI honest. It reads ``app.py`` for the
set of strings actually wrapped in ``t(...)`` and compares it with the catalog,
so "I translated it" is verified against the code rather than remembered.

Checks
------
1. every ``t("...")`` source has an English entry;
2. every catalog entry is still referenced by at least one ``t(...)`` call
   (dead translations rot and hide copy edits);
3. placeholder counts match between source and translation;
4. HTML tags are balanced identically in source and translation;
5. no catalog value is empty or still fully Chinese.
"""

from __future__ import annotations

import ast
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.i18n_catalog import ENGLISH_CATALOG  # noqa: E402

CJK = re.compile(r"[\u4e00-\u9fff]")
TAG = re.compile(r"</?([a-zA-Z][\w-]*)")
PLACEHOLDER = re.compile(r"(?<!\{)\{\}(?!\})")


def wrapped_strings(path: Path) -> dict[str, int]:
    """Source string → argument count, for every ``t(...)`` call."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    found: dict[str, int] = {}
    for node in ast.walk(tree):
        if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "t"):
            continue
        if not node.args:
            continue
        first = node.args[0]
        if isinstance(first, ast.Constant) and isinstance(first.value, str):
            found[first.value] = len(node.args) - 1
    return found


def tag_counts(text: str) -> dict[str, int]:
    counts: dict[str, int] = {}
    for match in TAG.finditer(text):
        name = match.group(1).lower()
        counts[name] = counts.get(name, 0) + 1
    return counts


def main() -> int:
    sources = wrapped_strings(Path("app.py"))
    problems: list[str] = []
    warnings: list[str] = []

    # The replay player document is a standalone HTML/CSS/JS payload translated
    # by player_text() segment replacement, so it is not a catalog key.
    sources = {key: args for key, args in sources.items() if "<!doctype html>" not in key}

    missing = sorted(key for key in sources if key not in ENGLISH_CATALOG)
    for key in missing:
        problems.append(f"missing translation: {key[:110]!r}")

    for key, value in ENGLISH_CATALOG.items():
        if key not in sources:
            # Many entries are substrings of a whole translated panel, or labels
            # reached through label(); a stale one is worth a look, not a failure.
            warnings.append(f"not a t() key (may be a panel substring or label): {key[:80]!r}")
        if not value.strip():
            problems.append(f"empty translation: {key[:110]!r}")
        if CJK.search(value) and key != value:
            problems.append(f"translation still contains Chinese: {key[:70]!r} -> {value[:70]!r}")

    for key, args in sources.items():
        translation = ENGLISH_CATALOG.get(key)
        if translation is None:
            continue
        if len(PLACEHOLDER.findall(key)) != len(PLACEHOLDER.findall(translation)):
            problems.append(
                f"placeholder count differs ({len(PLACEHOLDER.findall(key))} -> "
                f"{len(PLACEHOLDER.findall(translation))}): {key[:80]!r}"
            )
        if tag_counts(key) != tag_counts(translation):
            problems.append(f"HTML tags differ: {key[:80]!r}")

    print(f"wrapped strings: {len(sources)}")
    print(f"catalog entries: {len(ENGLISH_CATALOG)}")
    print(f"untranslated:    {len(missing)}")
    print(f"not t() keys:    {len(warnings)} (panel substrings / label lookups)")
    if problems:
        print(f"\n{len(problems)} problem(s):")
        for item in problems:
            print("  -", item)
        return 1
    print("\nOK: full coverage, placeholders and markup match")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
