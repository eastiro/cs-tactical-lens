"""Render every page in English and report text that is still Chinese.

The catalog audit proves every wrapped string has an entry.  This proves the
*rendered* result: it walks the real app through AppTest with the language
switched to English and flags any visible Chinese that survived — copy that was
never wrapped, labels built at runtime, iframe payload text.

Usage:
    python tasks/check_english.py
"""

from __future__ import annotations

import os
import re
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))
os.chdir(PROJECT_ROOT)

from streamlit.testing.v1 import AppTest  # noqa: E402

CJK = re.compile(r"[\u4e00-\u9fff]")
#: Chinese that is legitimate in an English build: the language switch itself and
#: the callout citation line, which names a Chinese-language source.
ALLOWED = (
    "中文",
    "5E 玩家版 Mirage 报点",
    "界面语言 / Language",
)


def visible_texts(at: AppTest) -> list[tuple[str, str]]:
    rows: list[tuple[str, str]] = []
    for kind in (
        "markdown", "caption", "title", "header", "subheader", "info", "warning",
        "error", "success", "metric", "button", "radio", "selectbox", "toggle",
        "multiselect", "checkbox", "slider",
    ):
        for element in at.get(kind):
            if kind == "markdown":
                value = getattr(element, "value", "")
            elif hasattr(element, "label"):
                value = getattr(element, "label", "") or ""
            else:
                value = str(getattr(element, "value", ""))
            body = getattr(element, "body", "") or ""
            rows.append((f"{kind}:{getattr(element, 'key', '') or ''}", f"{value} {body}"))
    return rows


def set_language(at: AppTest, code: str) -> None:
    """Switch language through the visible control, like a user would.

    Writing ``session_state`` directly is not enough here: AppTest rebuilds
    widget state on each run, and the segmented control's own value would
    overwrite the session key.  Using the widget also proves the switch works.
    """
    for control in at.get("button_group"):
        if getattr(control, "key", None) == "ui_language":
            control.set_value(code)
            at.run(timeout=120)
            return
    at.session_state["ui_language"] = code
    at.run(timeout=120)


def report(at: AppTest, screen: str) -> int:
    offenders = []
    for where, text in visible_texts(at):
        if not CJK.search(text):
            continue
        cleaned = text
        for allowed in ALLOWED:
            cleaned = cleaned.replace(allowed, "")
        if not CJK.search(cleaned):
            continue
        snippet = text.strip().replace("\n", " ")[:160]
        offenders.append(f"{where}: {snippet}")
    if offenders:
        print(f"\n{screen}: {len(offenders)} Chinese fragment(s) remain")
        for item in offenders[:40]:
            print("   ", item)
    else:
        print(f"{screen}: clean")
    return len(offenders)


def main() -> int:
    # English is the initial language for this check, which is exactly what an
    # English visitor sees.  Switching mid-session is a separate concern: it
    # resets composed option labels (see the language block in app.py).
    at = AppTest.from_file(str(PROJECT_ROOT / "app.py"))
    at.session_state["ui_language"] = "en"
    at.run(timeout=120)
    at.run(timeout=120)

    total = report(at, "workspace (en)")

    at.get("radio")[0].set_value("回放")
    at.run(timeout=120)
    at.run(timeout=120)
    for button in at.get("button"):
        if button.key == "load_manual_replay":
            button.click()
            at.run(timeout=180)
            break
    total += report(at, "replay (en)")

    for tool in ("战术模式", "复盘报告", "多场样本"):
        at.get("radio")[0].set_value("单场工具")
        at.run(timeout=120)
        for widget in at.get("radio"):
            if widget.key == "single_match_tool":
                widget.set_value(tool)
                at.run(timeout=120)
                break
        total += report(at, f"tool:{tool} (en)")

    print(f"\ntotal fragments: {total}")
    return 1 if total else 0


if __name__ == "__main__":
    raise SystemExit(main())
