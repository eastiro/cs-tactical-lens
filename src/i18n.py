"""Bilingual (Chinese / English) presentation layer for CS Tactical Lens.

The interface was written in Chinese first, so **Chinese is the source text** and
also the catalog key.  That is a deliberate engineering choice:

* a Chinese string with no English entry still renders correctly, so a missed
  translation degrades to "Chinese shown inside the English UI" rather than a
  blank panel, a ``KeyError`` or a broken layout;
* translations bind to the code by construction — the catalog is keyed on the
  literal in ``app.py``, so nobody has to maintain a parallel key namespace;
* ``scripts/audit_i18n.py`` can therefore *prove* coverage rather than guess.

Placeholders
------------
``t`` uses :meth:`str.format` conventions.  Positional placeholders ``{}`` are
produced automatically by the codemod in ``tasks/localize_codemod.py`` when it
rewrites an f-string, which lets a translation reorder words freely::

    t("{} · {} 场 · {}", team, matches, tier)
    # en: "{} matches · {} · {}"

Because the same ``{{`` / ``}}`` escaping rules apply to both f-strings and
:meth:`str.format`, HTML and CSS payloads embedded in a template keep working.

Language state
--------------
A Streamlit script run executes from top to bottom in one thread, so the active
language lives in a :class:`~contextvars.ContextVar` set at the top of
``app.py``.  Nothing here mutates module-level state, which keeps concurrently
running sessions from observing each other's language.
"""

from __future__ import annotations

from contextvars import ContextVar
from typing import Any, Mapping

from .i18n_catalog import ENGLISH_CATALOG, LABEL_CATALOG, PLAYER_CATALOG

CHINESE = "zh"
ENGLISH = "en"
LANGUAGES = (CHINESE, ENGLISH)

#: Text shown on the language switch itself.  These stay untranslated on
#: purpose: each option is written in its own language so it is recognisable
#: whichever language the interface is currently in.
LANGUAGE_LABELS = {CHINESE: "中文", ENGLISH: "English"}

DEFAULT_LANGUAGE = CHINESE

_active_language: ContextVar[str] = ContextVar("cs_tactical_lens_language", default=DEFAULT_LANGUAGE)


def normalize_language(value: object) -> str:
    """Return a supported language code, falling back to the default."""
    return value if isinstance(value, str) and value in LANGUAGES else DEFAULT_LANGUAGE


def set_language(value: object) -> str:
    """Activate *value* for the current script run and return the code used."""
    language = normalize_language(value)
    _active_language.set(language)
    return language


def get_language() -> str:
    return _active_language.get()


def is_english() -> bool:
    return _active_language.get() == ENGLISH


def t(source: str, *args: Any, **values: Any) -> str:
    """Return *source* in the active language.

    Unmapped Chinese text is returned unchanged so a missing translation is
    visible but harmless.  Interpolation happens only when arguments are
    supplied, which keeps literal braces in HTML/CSS/JS payloads untouched.
    """
    text = ENGLISH_CATALOG.get(source, source) if is_english() else source
    if not args and not values:
        return text
    try:
        return text.format(*args, **values)
    except (IndexError, KeyError, ValueError):
        # A translation that drops a placeholder must never break the page.
        # Returning the raw template keeps the defect visible in the UI.
        return text


def label(value: str) -> str:
    """Translate one display value: a label-table entry, a column header, or a formation.

    The tables in :mod:`src` stay Chinese so all existing logic, exports and tests
    keep their exact contract; only the rendered string changes.  Lookup order is
    label table → sentence catalog → formation glyphs: the first two hold the same
    kind of short display text, and sharing one function keeps table headers,
    cell values and select options consistent.
    """
    if not is_english():
        return value
    if value in LABEL_CATALOG:
        return LABEL_CATALOG[value]
    if value in ENGLISH_CATALOG:
        return ENGLISH_CATALOG[value]
    if any(glyph in value for glyph, _ in _FORMATION_GLYPHS):
        return formation(value, english=True)
    return value


def label_formatter(labels: Mapping[str, str] | None):
    """Build a Streamlit ``format_func`` whose language is fixed now.

    Two properties matter here:

    * **Captured language.** A ``format_func`` is re-evaluated outside the script
      thread (Streamlit and the test harness both resolve the current index by
      calling it), where the active-language ContextVar holds its default.  The
      labels are therefore resolved at construction time.
    * **Idempotence.** The caller value can arrive either raw (``de_mirage``) or
      already rendered (``"Falcons · 4 matches · standard sample"``).  Returning
      a known label unchanged keeps ``format_func(format_func(x)) ==
      format_func(x)``, which is what the index lookup relies on; without it a
      second call would append or garble text.
    """
    if not labels:
        return lambda value: value
    known = set(labels.values())

    def render(value: str) -> str:
        if value in labels:
            return labels[value]
        if value in known:
            return value
        return value

    return render


def bilingual_formatter(build):
    """Like :func:`label_formatter`, but tolerant of the other language's labels.

    Widgets whose options are composed labels keep their selection per widget
    key.  After a language switch the stored value is the *previous* language's
    rendering, which is not in the new option list, and Streamlit raises
    ``ValueError: ... is not in list`` while resolving the index.

    ``build()`` returns ``{option_key: label}`` for the active language, so it is
    called once per language and the renderings are merged: both the raw key and
    either language's label resolve to the current label.
    """
    current = get_language()
    per_language: dict[str, dict[str, str]] = {}
    try:
        for language in LANGUAGES:
            set_language(language)
            per_language[language] = build()
    finally:
        set_language(current)

    labels = per_language.get(current, {})
    merged: dict[str, str] = dict(labels)
    for language, rendered in per_language.items():
        if language == current:
            continue
        for key, text in rendered.items():
            if key in labels:
                merged.setdefault(text, labels[key])
    return label_formatter(merged)


#: Formation strings are assembled from zone glyphs, e.g. ``A0·B5·中0·匪家0``.
#: They are display values, not stored text, so they are translated by glyph.
#: Order matters: longer glyphs must be replaced first, otherwise ``·匪家`` is
#: partially consumed by ``·匪`` and leaves the trailing character behind.
_FORMATION_GLYPHS = (
    ("·匪家", "·Tspawn"),
    ("·警家", "·CTspawn"),
    ("·散", "·Mix"),
    ("·匪", "·T"),
    ("·警", "·CT"),
    ("·中", "·M"),
)


def formation(value: str, *, english: bool | None = None) -> str:
    """Translate a player-count structure label (``A0·B5·中0``) for display.

    ``english`` overrides the active language.  Callers that build a
    ``format_func`` must pass it explicitly: a formatter runs again outside the
    script thread, where the ContextVar no longer holds the chosen language.
    """
    use_english = is_english() if english is None else english
    if not use_english:
        return value
    text = value
    # Longest glyphs first so ``·匪家`` is not reduced to ``·T`` plus ``家``.
    for glyph, english_text in _FORMATION_GLYPHS:
        text = text.replace(glyph, english_text)
    return text


def player_text(html: str) -> str:
    """Translate the replay player payload (HTML/CSS/JS shipped to the iframe).

    The player is a single large template rather than markup rendered by
    Streamlit, so its copy is translated by whole-segment replacement.  Chinese
    mode skips the pass entirely and returns the payload untouched.
    """
    if not is_english():
        return html
    for source, translation in PLAYER_CATALOG.items():
        if source in html:
            html = html.replace(source, translation)
    return html
