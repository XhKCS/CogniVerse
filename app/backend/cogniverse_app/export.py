"""UTF-8 note exports.

Markdown is the source of truth. TeX export is a best-effort conversion of the
Markdown subset used in notes (headings, paragraphs, lists, code, math).
Formulas are text, never executed.
"""

from __future__ import annotations

import re
from datetime import UTC, datetime

MATH = re.compile(
    r"\$\$(?P<block>[\s\S]+?)\$\$|\\\[(?P<bracket>[\s\S]+?)\\\]|"
    r"(?<!\\)\$(?P<inline>[^$\n]+?)\$(?!\$)|\\\((?P<paren>[\s\S]+?)\\\)"
)
HEADING = re.compile(r"^(#{1,6})\s+(.*)$")
BULLET = re.compile(r"^\s*[-*+]\s+(.*)$")
NUMBERED = re.compile(r"^\s*\d+[.)]\s+(.*)$")
FENCE = re.compile(r"^\s*(```|~~~)")
TEX_SPECIAL = {
    "\\": r"\textbackslash{}",
    "{": r"\{",
    "}": r"\}",
    "$": r"\$",
    "&": r"\&",
    "#": r"\#",
    "_": r"\_",
    "%": r"\%",
    "~": r"\textasciitilde{}",
    "^": r"\textasciicircum{}",
}


def _comment(value: str) -> str:
    return " ".join(value.replace("%", "").split())[:200]


def _legacy_markdown(note: dict) -> str:
    lines = [f"# {note['name']}", ""]
    for item in note.get("items", []):
        lines += ["$$", item["edited_latex"], "$$", ""]
    return "\n".join(lines).rstrip()


def export_markdown(note: dict) -> str:
    body = (note.get("content_md") or "").rstrip()
    if not body:
        body = _legacy_markdown(note)
    header = (
        f"<!-- CogniVerse note: {_comment(note['name'])} | "
        f"exported {datetime.now(UTC).isoformat()} -->"
    )
    return f"{header}\n\n{body}\n"


def _escape_text(value: str) -> str:
    return "".join(TEX_SPECIAL.get(char, char) for char in value)


def _escape_url(value: str) -> str:
    return _escape_text(value).replace(" ", "%20")


def _inline(value: str) -> str:
    """Convert inline Markdown while protecting math spans."""
    math: list[tuple[str, str]] = []

    def hold(match: re.Match) -> str:
        body = (
            match.group("block")
            or match.group("bracket")
            or match.group("inline")
            or match.group("paren")
            or ""
        )
        display = match.group("block") is not None or match.group("bracket") is not None
        token = f"CVTEXMATH{len(math)}TOKEN"
        math.append((token, f"\\[{body}\\]" if display else f"${body}$"))
        return token

    value = MATH.sub(hold, value)
    value = _escape_text(value)
    value = re.sub(r"!\[([^\]]*)\]\(([^)]+)\)", r"\\textit{[图片：\1]}", value)
    value = re.sub(r"\*\*([^*]+)\*\*", r"\\textbf{\1}", value)
    value = re.sub(r"`([^`]+)`", r"\\texttt{\1}", value)
    value = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"\\emph{\1}", value)
    value = re.sub(
        r"\[([^\]]+)\]\(([^)]+)\)",
        lambda match: f"\\href{{{_escape_url(match.group(2))}}}{{{match.group(1)}}}",
        value,
    )
    for token, formula in math:
        value = value.replace(token, formula)
    return value


def _close_lists(output: list[str], environment: str | None) -> None:
    if environment:
        output.append(f"\\end{{{environment}}}")


def export_tex(note: dict) -> str:
    content = (note.get("content_md") or "").rstrip()
    if not content:
        content = _legacy_markdown(note)
    lines = content.splitlines()
    output: list[str] = [
        f"% CogniVerse note: {_comment(note['name'])}",
        f"% Exported at {datetime.now(UTC).isoformat()}",
        "% Best-effort Markdown -> LaTeX conversion. Review before compiling.",
        "% Chinese text: compile with XeLaTeX/LuaLaTeX and a CJK package (e.g. ctex).",
        r"\documentclass{article}",
        r"\usepackage{amsmath,amssymb}",
        r"\usepackage{hyperref}",
        r"\begin{document}",
        f"\\section*{{{_inline(note['name'])}}}",
        "",
    ]
    list_env: str | None = None
    in_code = False
    index = 0
    while index < len(lines):
        line = lines[index]
        stripped = line.strip()
        if FENCE.match(line):
            _close_lists(output, list_env)
            list_env = None
            if in_code:
                output += [r"\end{verbatim}", ""]
                in_code = False
            else:
                output += [r"\begin{verbatim}"]
                in_code = True
            index += 1
            continue
        if in_code:
            output.append(line)
            index += 1
            continue
        if not stripped:
            _close_lists(output, list_env)
            list_env = None
            output.append("")
            index += 1
            continue
        heading = HEADING.match(line)
        if heading:
            _close_lists(output, list_env)
            list_env = None
            level = min(len(heading.group(1)) - 1, 2)
            command = ("section", "subsection", "subsubsection")[level]
            output += [f"\\{command}*{{{_inline(heading.group(2))}}}", ""]
            index += 1
            continue
        if stripped.startswith("$$"):
            _close_lists(output, list_env)
            list_env = None
            body = [stripped[2:]]
            index += 1
            while index < len(lines) and "$$" not in lines[index]:
                body.append(lines[index])
                index += 1
            if index < len(lines):
                tail = lines[index]
                body.append(tail[: tail.index("$$")])
                index += 1
            output += [r"\[", "\n".join(body).strip(), r"\]", ""]
            continue
        bullet = BULLET.match(line)
        numbered = NUMBERED.match(line)
        if bullet or numbered:
            environment = "itemize" if bullet else "enumerate"
            if list_env != environment:
                _close_lists(output, list_env)
                output.append(f"\\begin{{{environment}}}")
                list_env = environment
            item = (bullet or numbered).group(1)
            output.append(f"\\item {_inline(item)}")
            index += 1
            continue
        if stripped.startswith(">"):
            _close_lists(output, list_env)
            list_env = None
            output += [r"\begin{quote}", _inline(stripped[1:].strip()), r"\end{quote}", ""]
            index += 1
            continue
        if stripped in {"---", "***", "___"}:
            _close_lists(output, list_env)
            list_env = None
            output += [r"\hrule", ""]
            index += 1
            continue
        _close_lists(output, list_env)
        list_env = None
        output += [_inline(stripped), ""]
        index += 1
    _close_lists(output, list_env)
    if in_code:
        output += [r"\end{verbatim}", ""]
    output += [r"\end{document}", ""]
    return "\n".join(output)
