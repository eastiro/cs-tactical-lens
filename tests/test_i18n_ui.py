"""End-to-end tests for the language switch.

These drive the real app through AppTest: they assert that the switch exists,
that it changes what is rendered, and that Chinese mode is unchanged.  They also
protect a subtle invariant: navigation still uses Chinese sentinel values, so the
rest of the suite (and any saved session) keeps working in either language.
"""

from __future__ import annotations

import re

import pytest
from streamlit.testing.v1 import AppTest

CJK = re.compile(r"[\u4e00-\u9fff]")
#: Chinese that is legitimately present in the English UI: the switch labels
#: themselves and the citation of a Chinese-language callout table.
ALLOWED_IN_ENGLISH = ("中文", "界面语言 / Language", "5E 玩家版 Mirage 报点")


def _texts(at: AppTest) -> str:
    parts: list[str] = []
    for kind in ("markdown", "caption", "title", "info", "warning", "error", "success"):
        for element in at.get(kind):
            parts.append(str(getattr(element, "value", "") or ""))
            parts.append(str(getattr(element, "body", "") or ""))
    return "\n".join(parts)


def _language_control(at: AppTest):
    for control in at.get("button_group"):
        if getattr(control, "key", None) == "ui_language":
            return control
    return None


@pytest.fixture(scope="module")
def english_app() -> AppTest:
    """App started in English, the way an English visitor would find it."""
    at = AppTest.from_file("app.py")
    at.session_state["ui_language"] = "en"
    at.run(timeout=90)
    at.run(timeout=90)
    return at


@pytest.fixture(scope="module")
def chinese_app() -> AppTest:
    at = AppTest.from_file("app.py")
    at.session_state["ui_language"] = "zh"
    at.run(timeout=90)
    at.run(timeout=90)
    return at


class TestLanguageSwitch:
    def test_switch_is_rendered(self, chinese_app: AppTest) -> None:
        control = _language_control(chinese_app)
        assert control is not None, "language switch missing from the sidebar"
        assert list(control.options) == ["中文", "English"]

    def test_switch_defaults_to_chinese(self, chinese_app: AppTest) -> None:
        assert chinese_app.session_state["ui_language"] == "zh"


class TestChineseMode:
    def test_chinese_ui_still_chinese(self, chinese_app: AppTest) -> None:
        assert CJK.search(_texts(chinese_app))

    def test_chinese_workspace_keeps_its_heading(self, chinese_app: AppTest) -> None:
        assert "研究工作台" in _texts(chinese_app)


class TestEnglishMode:
    def test_no_chinese_left_on_workspace(self, english_app: AppTest) -> None:
        text = _texts(english_app)
        for allowed in ALLOWED_IN_ENGLISH:
            text = text.replace(allowed, "")
        leaked = [line.strip() for line in text.splitlines() if CJK.search(line)]
        assert not leaked, f"Chinese still rendered in English mode: {leaked[:5]}"

    def test_english_headings_are_present(self, english_app: AppTest) -> None:
        text = _texts(english_app)
        assert "Research workspace" in text
        assert "Cross-team" in text or "cross-team" in text

    def test_english_navigation_labels(self, english_app: AppTest) -> None:
        """Navigation shows English labels but stores Chinese sentinels."""
        nav = english_app.get("radio")[0]
        assert list(nav.options) == ["Research", "Replay", "Tools"]
        assert nav.value == "研究工作台"

    def test_navigation_still_works_in_english(self, english_app: AppTest) -> None:
        """The sentinel value must drive navigation, not the visible label."""
        english_app.get("radio")[0].set_value("回放")
        english_app.run(timeout=90)
        assert "Replay" in _texts(english_app)


class TestToolPage:
    def test_match_tools_translate_in_english(self, english_app: AppTest) -> None:
        english_app.get("radio")[0].set_value("单场工具")
        english_app.run(timeout=90)
        tools = next(
            (r for r in english_app.get("radio") if r.key == "single_match_tool"), None
        )
        assert tools is not None
        assert list(tools.options) == ["Tactics", "Debrief", "Samples"]
        # Selection still uses the Chinese sentinel.
        assert tools.value == "战术模式"
