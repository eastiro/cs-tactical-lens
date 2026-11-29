"""Tests for the bilingual presentation layer.

The Chinese source strings are the catalog keys, so these tests double as a
contract: they fail loudly if a translation stops matching its source, a
placeholder is dropped, or Chinese output changes.
"""

from __future__ import annotations

import re

import pytest

from src.i18n import (
    CHINESE,
    ENGLISH,
    ENGLISH_CATALOG,
    LANGUAGES,
    bilingual_formatter,
    formation,
    get_language,
    is_english,
    label,
    label_formatter,
    normalize_language,
    set_language,
    t,
)

CJK = re.compile(r"[\u4e00-\u9fff]")
PLACEHOLDER = re.compile(r"(?<!\{)\{\}(?!\})")


@pytest.fixture(autouse=True)
def _restore_language():
    """Every test starts in Chinese and leaves the language as it found it."""
    previous = get_language()
    set_language(CHINESE)
    yield
    set_language(previous)


class TestLanguageState:
    def test_default_is_chinese(self) -> None:
        assert get_language() == CHINESE
        assert not is_english()

    def test_set_language_switches(self) -> None:
        assert set_language(ENGLISH) == ENGLISH
        assert is_english()
        assert set_language(CHINESE) == CHINESE
        assert not is_english()

    @pytest.mark.parametrize("value", [None, "", "fr", 3, object()])
    def test_unsupported_values_fall_back_to_chinese(self, value: object) -> None:
        assert normalize_language(value) == CHINESE
        assert set_language(value) == CHINESE

    def test_languages_cover_the_switch(self) -> None:
        assert LANGUAGES == (CHINESE, ENGLISH)


class TestTranslate:
    def test_chinese_mode_returns_source_untouched(self) -> None:
        source = "这是一个没有翻译的句子"
        assert t(source) == source

    def test_english_mode_translates_known_string(self) -> None:
        set_language(ENGLISH)
        assert t("手枪局") == "Pistol round"

    def test_english_mode_keeps_unknown_string(self) -> None:
        """A missing translation must degrade to Chinese, never to a blank."""
        set_language(ENGLISH)
        assert t("这句话还没有翻译") == "这句话还没有翻译"

    def test_placeholders_are_filled_in_order(self) -> None:
        set_language(ENGLISH)
        rendered = t("{} · {} 场 · {}", "Falcons", 4, "standard sample")
        assert rendered == "Falcons · 4 matches · standard sample"

    def test_a_translation_may_reorder_placeholders(self) -> None:
        set_language(ENGLISH)
        assert ENGLISH_CATALOG["{} 秒"] == "{} s"
        assert t("{} 秒", 15) == "15 s"

    def test_missing_placeholder_does_not_raise(self) -> None:
        """A bad translation must not take the page down."""
        set_language(ENGLISH)
        # "手枪局" has no placeholders, but formatting is requested anyway.
        assert t("手枪局", "extra") == "Pistol round"

    def test_braces_in_payload_survive_without_arguments(self) -> None:
        """HTML/CSS braces must not be treated as format fields."""
        css = "<style>.a{color:red}</style>中文"
        assert t(css) == css


class TestCatalogContract:
    def test_catalog_values_are_not_empty(self) -> None:
        for source, translation in ENGLISH_CATALOG.items():
            assert translation.strip(), f"empty translation for {source!r}"

    def test_translations_drop_the_source_chinese(self) -> None:
        for source, translation in ENGLISH_CATALOG.items():
            if CJK.search(source) and source != translation:
                assert not CJK.search(translation), (
                    f"translation still holds Chinese: {source!r} -> {translation!r}"
                )

    def test_placeholder_counts_match(self) -> None:
        for source, translation in ENGLISH_CATALOG.items():
            assert len(PLACEHOLDER.findall(source)) == len(PLACEHOLDER.findall(translation)), (
                f"placeholder mismatch for {source!r} -> {translation!r}"
            )

    def test_html_tags_are_preserved(self) -> None:
        tag = re.compile(r"</?([a-zA-Z][\w-]*)")
        for source, translation in ENGLISH_CATALOG.items():
            if "<" not in source or source == translation:
                continue
            assert sorted(tag.findall(source)) == sorted(tag.findall(translation)), (
                f"HTML tags differ for {source!r}"
            )


class TestLabelTables:
    def test_chinese_mode_passes_labels_through(self) -> None:
        assert label("B 二楼") == "B 二楼"

    def test_known_area_is_translated(self) -> None:
        set_language(ENGLISH)
        assert label("B 二楼") == "B apartments"
        assert label("拱门") == "Connector"

    def test_unknown_label_is_left_alone(self) -> None:
        set_language(ENGLISH)
        assert label("SomeUnmappedArea") == "SomeUnmappedArea"

    def test_economy_class_labels_translate(self) -> None:
        set_language(ENGLISH)
        assert label("全起") == "Full buy"
        assert label("刚枪") == "Force buy"


class TestFormation:
    def test_chinese_mode_is_identity(self) -> None:
        assert formation("A0·B5·中0·匪家0") == "A0·B5·中0·匪家0"

    def test_english_translates_each_glyph(self) -> None:
        set_language(ENGLISH)
        assert formation("A0·B5·中0·匪家0") == "A0·B5·M0·Tspawn0"

    def test_longest_glyph_wins(self) -> None:
        """``·匪家`` must not be reduced to ``·T`` plus a stray character."""
        set_language(ENGLISH)
        assert "家" not in formation("A1·B4·中0·匪家0")

    def test_english_override_ignores_active_language(self) -> None:
        """Formatters run outside the script thread, so they pass the flag."""
        set_language(CHINESE)
        assert formation("A0·B5·中1", english=True) == "A0·B5·M1"
        assert formation("A0·B5·中1", english=False) == "A0·B5·中1"


class TestFormatters:
    def test_chinese_mode_returns_value_unchanged(self) -> None:
        formatter = label_formatter(None)
        assert formatter("研究工作台") == "研究工作台"

    def test_english_mode_maps_keys_to_labels(self) -> None:
        formatter = label_formatter({"a": "研究工作台"})
        assert formatter("a") == "研究工作台"

    def test_formatter_is_idempotent(self) -> None:
        """Streamlit re-applies format_func when resolving the index."""
        formatter = label_formatter({"a": "First"})
        assert formatter(formatter("a")) == "First"

    def test_formatter_passes_unknown_values_through(self) -> None:
        formatter = label_formatter({"a": "First"})
        assert formatter("zzz") == "zzz"

    def test_bilingual_formatter_accepts_either_language(self) -> None:
        """A stale selection from the other language must still resolve."""
        set_language(ENGLISH)
        formatter = bilingual_formatter(
            lambda: {"a": "Number one" if is_english() else "一号"}
        )
        assert formatter("a") == "Number one"
        assert formatter("一号") == "Number one"

    def test_bilingual_formatter_restores_language(self) -> None:
        set_language(ENGLISH)
        bilingual_formatter(lambda: {"a": "x"})
        assert get_language() == ENGLISH
