"""Layer-A equivalence: strict command aliases only."""

from cogniverse.common.latex import canonicalize_tokens


def test_strict_aliases_are_equivalent():
    assert canonicalize_tokens((r"\le", "x")) == (r"\leq", "x")
    assert canonicalize_tokens((r"\ge", "x")) == (r"\geq", "x")
    assert canonicalize_tokens((r"\ne", "x")) == (r"\neq", "x")
    assert canonicalize_tokens((r"\to", "x")) == (r"\rightarrow", "x")
    assert canonicalize_tokens((r"\lt", "x")) == ("<", "x")
    assert canonicalize_tokens((r"\gt", "x")) == (">", "x")


def test_ellipsis_and_braces_are_not_in_strict_layer():
    assert canonicalize_tokens((r"\ldots",)) == (r"\ldots",)
    assert canonicalize_tokens((r"\cdots",)) == (r"\cdots",)
    assert canonicalize_tokens(("{", "x", "}")) == ("{", "x", "}")
