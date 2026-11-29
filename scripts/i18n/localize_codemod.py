"""Codemod: localize app.py into translatable ``t(...)`` calls.

Two rewrites, both AST-driven so the result is reproducible and reviewable:

1. **f-strings containing Chinese** become ``t(template, \u2026args)`` where the
   literal parts are merged into one template and every replacement field
   becomes the next positional placeholder.  Braces in the source that were
   escaped (``{{``) are re-escaped for :meth:`str.format` — the two syntaxes
   agree on that rule, so no new escaping bugs are introduced.
2. **plain string literals with Chinese** become ``t("...")``.

Only literals in display positions are rewritten.  Comparisons, dict keys and
other logic sites are left exactly as they are, because changing them would
change behaviour rather than presentation.

Run ``--check`` for a dry run.
"""

from __future__ import annotations

import ast
import re
import sys
from pathlib import Path

CJK = re.compile(r"[\u4e00-\u9fff]")

#: The replay player document (``round_playback_html``) is translated by
#: :func:`src.i18n.player_text`; its braces belong to CSS and JavaScript.
PLAYER_TEMPLATE_LINES: frozenset[int] = frozenset({578})

#: Attribute/method names whose arguments are logic inputs, never display text.
LOGIC_CALLS = {
    "get", "pop", "setdefault", "eq", "ne", "isin", "startswith", "endswith",
    "casefold", "split", "replace", "format", "items", "keys", "values",
}

#: Hand-maintained exceptions: statement → why it must stay untranslated.
#:
#: The navigation sentinels (``研究工作台`` / ``回放`` / ``单场工具``) are the
#: *values* of the page radios and are compared with ``==`` throughout, so they
#: are keys, not copy.  Only their visible labels are translated, through
#: ``format_func``.  Column names behave the same way: a frame keeps its raw
#: Chinese headers internally and the table renders translated headers.
SKIP_LINES = {
    124: "coverage tier table, looked up by tier key",
    125: "coverage tier table, looked up by tier key",
    126: "coverage tier table, looked up by tier key",
    1289: "route matrix cell glyph",
    1325: "route matrix hover text built from glyphs",
    1346: "heatmap axis tick label",
    1383: "legacy screen alias map",
    1384: "legacy screen alias map",
    1385: "legacy screen alias map",
    1386: "legacy screen alias map",
    1387: "legacy screen alias map",
    1388: "legacy screen alias map",
    1395: "screen default sentinel",
    1396: "screen default sentinel",
    1401: "screen identity check",
    1402: "screen identity check",
    1403: "screen identity check",
    1503: "?? placeholder sentinel compared downstream",
    1504: "?? placeholder sentinel compared downstream",
    1639: "screen dispatch",
    1653: "screen dispatch",
    1659: "metadata fallback value",
    1800: "layer sentinel",
    1889: "screen dispatch",
    1981: "screen dispatch",
    2389: "screen dispatch",
    2601: "screen dispatch",
    2873: "screen dispatch",
}


def _render_field(part: ast.FormattedValue) -> str:
    """Reproduce one f-string replacement field as a ``format(...)`` call.

    The codemod must preserve rendering exactly, so the field's own conversion
    and format spec are replayed rather than dropped::

        f"{share:.0%}"  ->  format(share, ".0%")
        f"{n:>8}"       ->  format(n, ">8")
        f"{name!r}"     ->  repr(name)
    """
    expr = ast.unparse(part.value)
    if part.format_spec is not None:
        spec = "".join(
            value.value
            for value in part.format_spec.values
            if isinstance(value, ast.Constant) and isinstance(value.value, str)
        )
        if part.conversion != -1:
            expr = _apply_conversion(expr, part.conversion)
        return f"format({expr}, {spec!r})"
    if part.conversion != -1:
        return _apply_conversion(expr, part.conversion)
    return expr


def _apply_conversion(expr: str, conversion: int) -> str:
    """Apply ``!s`` / ``!r`` / ``!a`` the way an f-string would."""
    flag = chr(conversion)
    if flag == "r":
        return f"repr({expr})"
    if flag == "s":
        return f"str({expr})"
    return f"ascii({expr})"


class Rewriter(ast.NodeVisitor):
    def __init__(self, source: str, tree: ast.AST) -> None:
        self.source = source
        self.parents: dict[ast.AST, ast.AST] = {}
        for parent in ast.walk(tree):
            for child in ast.iter_child_nodes(parent):
                self.parents[child] = parent
        self.edits: list[tuple[int, int, int, int, str, str]] = []
        self.skipped: list[tuple[int, str]] = []

    # -- classification ---------------------------------------------------
    def _effective_parent(self, node: ast.AST) -> ast.AST | None:
        """Look through container literals to find the *real* consumer of a string.

        ``df[["a", "b"]]`` puts the column names inside a ``List`` whose parent
        is the ``Subscript``; the names are still keys, so the walk must not
        stop at the list.
        """
        parent = self.parents.get(node)
        while isinstance(parent, (ast.List, ast.Tuple, ast.Set, ast.Starred)):
            parent = self.parents.get(parent)
        return parent

    def _is_logic(self, node: ast.AST) -> bool:
        parent = self._effective_parent(node)
        if isinstance(parent, ast.Subscript) and parent.slice is not None:
            # Covers both df["col"] and df[["col", ...]].
            return True
        direct = self.parents.get(node)
        if isinstance(direct, ast.Dict) and any(key is node for key in direct.keys if key is not None):
            return True
        if isinstance(direct, ast.Compare) or isinstance(parent, ast.Compare):
            return True
        if isinstance(parent, ast.Call) and isinstance(parent.func, ast.Attribute):
            # ``rename`` re-keys a frame: its literals must match the raw column
            # names that the rest of the page selects with.
            if parent.func.attr in {"rename"}:
                return True
            if parent.func.attr in LOGIC_CALLS:
                return True
        return False

    # -- visitors ---------------------------------------------------------
    def visit_JoinedStr(self, node: ast.JoinedStr) -> None:
        if node.lineno in SKIP_LINES:
            self.skipped.append((node.lineno, "listed"))
            return
        # A f-string is only rewritten when its *text* parts carry Chinese.
        text_parts = [p.value for p in node.values if isinstance(p, ast.Constant) and isinstance(p.value, str)]
        if not any(CJK.search(part) for part in text_parts):
            return
        if self._is_logic(node):
            self.skipped.append((node.lineno, "logic position"))
            return
        template = ""
        args: list[str] = []
        for part in node.values:
            if isinstance(part, ast.Constant) and isinstance(part.value, str):
                # ``{`` and ``}`` inside an f-string literal must be doubled for
                # str.format.  Python already stored them unescaped, so escape
                # here exactly once.
                template += part.value.replace("{", "{{").replace("}", "}}")
            elif isinstance(part, ast.FormattedValue):
                # Render the field with its own conversion/format spec, then pass
                # the finished string in as an argument.  This keeps the exact
                # rendering (``{share:.0%}``, ``{n:>8}``, ``{x!r}``) while still
                # producing one whole-sentence template, which is what makes a
                # natural English word order possible.
                args.append(_render_field(part))
                template += "{}"
            else:  # pragma: no cover - defensive
                return
        if not CJK.search(template) and not args:
            return
        call = "t(" + ", ".join([repr(template), *args]) + ")"
        self.edits.append(
            (node.lineno, node.col_offset, node.end_lineno, node.end_col_offset, call, template)
        )

    def _wrap_text_runs(self, node: ast.JoinedStr) -> None:
        """Turn each Chinese text run of an f-string into a real ``{t(...)}`` field.

        Used for f-strings that carry a format spec or conversion, where
        ``str.format`` would render differently.  The replacement has to be a
        *replacement field*, not a bare ``t(...)``: text written between the
        quotes of an f-string is literal, so inserting ``t('...')`` directly
        would print that source code instead of calling it.
        """
        for part in node.values:
            if not (isinstance(part, ast.Constant) and isinstance(part.value, str)):
                continue
            if not CJK.search(part.value) or "\n" in part.value:
                continue
            if self._is_logic(node):
                continue
            self.edits.append(
                (
                    part.lineno,
                    part.col_offset,
                    part.end_lineno,
                    part.end_col_offset,
                    "{t(" + repr(part.value) + ")}",
                    part.value,
                )
            )

    def visit_Constant(self, node: ast.Constant) -> None:
        if not isinstance(node.value, str) or not CJK.search(node.value):
            return
        if node.lineno in SKIP_LINES:
            self.skipped.append((node.lineno, "listed"))
            return
        if self._is_logic(node):
            self.skipped.append((node.lineno, node.value.strip()[:44]))
            return
        if node.lineno in PLAYER_TEMPLATE_LINES:
            # The replay player is a whole HTML document; it is translated by
            # player_text() so its CSS/JS braces never pass through format().
            self.skipped.append((node.lineno, "player template"))
            return
        literal = repr(node.value)
        self.edits.append(
            (node.lineno, node.col_offset, node.end_lineno, node.end_col_offset, f"t({literal})", node.value)
        )


def _byte_to_char(row: str, byte_col: int) -> int:
    """Convert an ``ast`` column offset (UTF-8 bytes) to a string index.

    ``ast`` reports ``col_offset`` in UTF-8 bytes, but Python strings are indexed
    by code point.  The interface is full of Chinese text, where one character is
    three bytes, so using the raw offset silently splices text into the middle of
    a word.  Decoding a prefix and measuring it is exact for any content.
    """
    try:
        return len(row.encode("utf-8")[:byte_col].decode("utf-8"))
    except UnicodeDecodeError:  # pragma: no cover - offset inside a character
        return byte_col


def apply(path: Path, edits: list[tuple[int, int, int, int, str, str]]) -> None:
    """Apply edits to the whole file, supporting spans that cross lines.

    Offsets are converted to absolute indices first, so a multi-line f-string
    (``<div class="workspace-command">`` blocks) is replaced as one unit instead
    of being skipped.  Edits are applied bottom-up so earlier offsets stay valid.
    """
    text = path.read_text(encoding="utf-8")
    line_starts = [0]
    for line in text.splitlines(keepends=True):
        line_starts.append(line_starts[-1] + len(line))

    def absolute(line: int, byte_col: int) -> int:
        row_start = line_starts[line - 1]
        row_end = line_starts[line] if line < len(line_starts) else len(text)
        return row_start + _byte_to_char(text[row_start:row_end], byte_col)

    spans = []
    for line, col, end_line, end_col, replacement, _ in edits:
        spans.append((absolute(line, col), absolute(end_line, end_col), replacement))

    for start, stop, replacement in sorted(spans, reverse=True):
        text = text[:start] + replacement + text[stop:]
    path.write_text(text, encoding="utf-8", newline="\n")


def main() -> int:
    path = Path(sys.argv[1] if len(sys.argv) > 1 else "app.py")
    source = path.read_text(encoding="utf-8")
    tree = ast.parse(source)
    rewriter = Rewriter(source, tree)
    rewriter.visit(tree)

    templates = sorted({edit[5] for edit in rewriter.edits})
    print(f"rewrites: {len(rewriter.edits)}  (templates: {len(templates)})")
    print(f"left as-is: {len(rewriter.skipped)}")
    for line, reason in sorted(rewriter.skipped):
        print(f"   {line:5d}  {reason}")

    if "--check" not in sys.argv:
        apply(path, rewriter.edits)
        print("applied")

    Path("tasks/templates.txt").write_text("\n".join(templates), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
