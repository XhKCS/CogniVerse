"""Shared lexical LaTeX normalization and symbol tokenization."""

import re
from dataclasses import dataclass

NORMALIZER_VERSION = "latex-v1"
SCORING_NORMALIZER_VERSION = "latex-v2-strict"
PARTS = re.compile(r"\\[a-zA-Z]+|\\[\s\S]|\s+|[\s\S]", re.UNICODE)
CONTROL_WORD = re.compile(r"\\[a-zA-Z]+\Z")
ASCII_LETTER = re.compile(r"[a-zA-Z]")
TEXT_MACROS = {
    r"\text",
    r"\textnormal",
    r"\textrm",
    r"\textbf",
    r"\textit",
    r"\textsf",
    r"\texttt",
    r"\mbox",
}
ALIASES = {r"\dfrac": r"\frac"}

# Layer-A scoring aliases: commands that LaTeX defines as equivalent.  Do not
# add \ldots/\cdots (different commands/glyphs) or brace/layout changes here.
STRICT_SCORING_ALIASES = {
    r"\to": r"\rightarrow",
    r"\le": r"\leq",
    r"\ge": r"\geq",
    r"\ne": r"\neq",
    r"\lt": "<",
    r"\gt": ">",
}


def canonicalize_tokens(tokens: tuple[str, ...]) -> tuple[str, ...]:
    """Apply only the strict layer-A command aliases for scoring."""
    return tuple(STRICT_SCORING_ALIASES.get(token, token) for token in tokens)
FENCE = re.compile(
    r"```(?:latex|tex|math)?[ \t]*\r?\n([\s\S]+?)\r?\n```", re.IGNORECASE
)
PROSE = re.compile(
    r"^(?:here\s+(?:is|are)|(?:the\s+)?(?:answer|formula|equation|expression|latex)\s*(?:is\b|:)|"
    r"this\s+(?:is|expression)|therefore\b|where\b|"
    r"(?:[a-z]{3,}\s+){2,}[a-z]{3,}\b)",
    re.IGNORECASE,
)
UNSAFE_MACROS = {
    r"\def",
    r"\gdef",
    r"\edef",
    r"\xdef",
    r"\let",
    r"\futurelet",
    r"\global",
    r"\newcommand",
    r"\renewcommand",
    r"\providecommand",
    r"\includegraphics",
    r"\href",
    r"\url",
    r"\htmlClass",
    r"\htmlId",
    r"\htmlStyle",
    r"\htmlData",
    r"\input",
    r"\include",
    r"\write",
    r"\openin",
    r"\openout",
    r"\read",
}
MAX_OUTPUT_CHARS = 8192


@dataclass(frozen=True)
class Analysis:
    latex: str
    tokens: tuple[str, ...]
    error: str | None
    strict: bool


def unwrap_output(value: str) -> str:
    value = value.strip()
    while value:
        fence = FENCE.fullmatch(value)
        if fence:
            value = fence[1].strip()
            continue
        for start, end in ((r"\[", r"\]"), (r"\(", r"\)"), ("$$", "$$"), ("$", "$")):
            if (
                not value.startswith(start)
                or not value.endswith(end)
                or len(value) < len(start) + len(end)
            ):
                continue
            inner = value[len(start) : -len(end)].strip()
            # A dollar-delimited wrapper cannot contain another unescaped dollar.
            if (
                start.startswith("$")
                and not inner.startswith("$")
                and "$" in PARTS.findall(inner)
            ):
                continue
            if start.startswith("\\") and (
                start in PARTS.findall(inner) or end in PARTS.findall(inner)
            ):
                continue
            value = inner
            break
        else:
            return value
    return value


def _tokens(value: str) -> tuple[tuple[str, ...], str | None]:
    tokens, literal_groups = [], []
    awaiting_text = False
    error = None
    for part in PARTS.findall(value):
        if part.isspace():
            if literal_groups and literal_groups[-1]:
                tokens.extend(part.replace("\r\n", "\n"))
            continue
        if part == "{":
            literal_groups.append(
                awaiting_text or bool(literal_groups and literal_groups[-1])
            )
        elif part == "}":
            if literal_groups:
                literal_groups.pop()
            else:
                error = error or "UNBALANCED_BRACES"
        if part in UNSAFE_MACROS:
            error = error or "UNSAFE_MACRO"
        if part in {"$", "`", "%", "\\"} or any(
            ord(char) < 32 for char in part if not char.isspace()
        ):
            error = error or "INVALID_FORMAT"
        tokens.append(ALIASES.get(part, part))
        awaiting_text = part in TEXT_MACROS
    if literal_groups:
        error = error or "UNBALANCED_BRACES"
    return tuple(tokens), error


def detokenize(tokens: tuple[str, ...]) -> str:
    result = []
    for index, token in enumerate(tokens):
        if (
            index
            and CONTROL_WORD.fullmatch(tokens[index - 1])
            and ASCII_LETTER.match(token)
        ):
            result.append(" ")
        result.append(token)
    return "".join(result)


def analyze_latex(raw: str) -> Analysis:
    clipped = raw[:MAX_OUTPUT_CHARS]
    inner = unwrap_output(clipped)
    tokens, error = _tokens(inner)
    if not inner:
        error = "EMPTY_OUTPUT"
    elif any(PROSE.match(line.strip()) for line in inner.splitlines()):
        error = error or "EXPLANATORY_TEXT"
    if len(raw) > MAX_OUTPUT_CHARS:
        error = "OUTPUT_TOO_LONG"
    return Analysis(
        detokenize(tokens), tokens, error, error is None and inner == raw.strip()
    )


def normalize_latex(raw: str) -> str:
    return analyze_latex(raw).latex


def tokenize_latex(raw: str) -> tuple[str, ...]:
    return analyze_latex(raw).tokens


def structure(tokens: tuple[str, ...]) -> list[str]:
    found = set(tokens)
    tags = [
        tag
        for tag, syntax in {
            "fraction": {r"\frac"},
            "subscript": {"_"},
            "superscript": {"^"},
            "root": {r"\sqrt"},
            "integral_sum": {r"\int", r"\sum"},
        }.items()
        if found & syntax
    ]
    if re.search(r"\\begin\{(?:[pbBvV]?matrix\*?|array)\}", detokenize(tokens)):
        tags.append("matrix")
    depth = 0
    for token in tokens:
        depth += (token == "{") - (token == "}")
        if depth >= 2:
            tags.append("nested")
            break
    return tags or ["plain"]
