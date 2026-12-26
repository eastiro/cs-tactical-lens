"""Snapshot every rendered text element of each page, for a before/after diff.

The bilingual refactor's central promise is that Chinese mode keeps rendering
exactly what it rendered before.  Tests assert a handful of phrases; this tool
compares *all* of them, so a regression in an unasserted caption still shows up.

Usage:
    python tasks/snapshot_ui.py before.json
    python tasks/snapshot_ui.py after.json
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
# AppTest spawns the script with its own sys.path, so make the project root
# importable and make relative data paths resolve the way the app expects.
sys.path.insert(0, str(PROJECT_ROOT))
os.chdir(PROJECT_ROOT)

from streamlit.testing.v1 import AppTest  # noqa: E402

ELEMENT_KINDS = ("markdown", "caption", "title", "header", "subheader", "info", "warning", "error", "success", "metric")


def collect(at: AppTest) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    for kind in ELEMENT_KINDS:
        for index, element in enumerate(at.get(kind)):
            value = getattr(element, "value", None)
            if value is None:
                value = getattr(element, "label", "")
            body = getattr(element, "body", None)
            rows.append(
                {
                    "kind": kind,
                    "index": str(index),
                    "value": str(value),
                    "body": "" if body is None else str(body),
                }
            )
    for kind in ("button", "radio", "selectbox", "toggle", "multiselect", "checkbox", "slider"):
        for index, element in enumerate(at.get(kind)):
            rows.append(
                {
                    "kind": kind,
                    "index": str(index),
                    "value": getattr(element, "label", "") or "",
                    "body": "",
                }
            )
    return rows


def navigate(at: AppTest, screen: str, tool: str | None = None) -> None:
    at.get("radio")[0].set_value(screen)
    at.run(timeout=60)
    if tool is not None:
        for widget in at.get("radio"):
            if widget.key == "single_match_tool":
                widget.set_value(tool)
                at.run(timeout=60)
                break


def snapshot() -> dict[str, list[dict[str, str]]]:
    result: dict[str, list[dict[str, str]]] = {}

    at = AppTest.from_file(str(PROJECT_ROOT / "app.py"))
    at.run(timeout=90)
    result["workspace"] = collect(at)

    # Manual replay path: profile -> match -> load.
    at.get("radio")[0].set_value("回放")
    at.run(timeout=90)
    at.run(timeout=90)
    for button in at.get("button"):
        if button.key == "load_manual_replay":
            button.click()
            at.run(timeout=120)
            break
    result["replay"] = collect(at)

    for tool in ("战术模式", "复盘报告", "多场样本"):
        navigate(at, "单场工具", tool)
        result[f"tool:{tool}"] = collect(at)

    return result


if __name__ == "__main__":
    target = Path(sys.argv[1] if len(sys.argv) > 1 else "snapshot.json")
    data = snapshot()
    target.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    total = sum(len(rows) for rows in data.values())
    print(f"wrote {target} with {len(data)} screens / {total} elements")
