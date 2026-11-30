import pytest

from cogniverse.common.latex import analyze_latex, normalize_latex, tokenize_latex


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (r"\sin x", r"\sin x"),
        (r"\sinx", r"\sinx"),
        (r"\text{a b} + \text{a  b}", r"\text{a b}+\text{a  b}"),
        (r"\left\{ x \right\}", r"\left\{x\right\}"),
        (r"a \ b \, c", r"a\ b\,c"),
        (
            r"\begin{matrix} a & b \\ c & d \end{matrix}",
            r"\begin{matrix}a&b\\c&d\end{matrix}",
        ),
        ("```LaTeX\n$$ " + r"\dfrac {a} {b}" + " $$\n```", r"\frac{a}{b}"),
        (r"\[\frac{a}{b}\]", r"\frac{a}{b}"),
        ("12 + 3", "12+3"),
    ],
)
def test_normalization_is_idempotent(raw, expected):
    out = analyze_latex(raw)
    assert out.error is None
    assert out.latex == expected
    assert normalize_latex(out.latex) == out.latex
    assert tokenize_latex(out.latex) == out.tokens


def test_tokenizer_stays_independent_of_models():
    assert tokenize_latex(r"\sin x") == (r"\sin", "x")
    assert tokenize_latex(r"\sinx") == (r"\sinx",)
    assert tokenize_latex(r"x^{12}") == ("x", "^", "{", "1", "2", "}")
    assert tokenize_latex(r"\text{a b}") != tokenize_latex(r"\text{ab}")


@pytest.mark.parametrize(
    ("raw", "failure"),
    [
        ("", "EMPTY_OUTPUT"),
        ("The answer is x+1", "EXPLANATORY_TEXT"),
        ("x+1\nHere is the answer", "EXPLANATORY_TEXT"),
        ("```latex\nx\n```\nextra", "INVALID_FORMAT"),
        ("$x$ + $y$", "INVALID_FORMAT"),
        ("x_{", "UNBALANCED_BRACES"),
        (r"\input{file}", "UNSAFE_MACRO"),
        (r"\gdef\x{1}\x", "UNSAFE_MACRO"),
    ],
)
def test_bad_outputs_are_kept_but_flagged(raw, failure):
    assert analyze_latex(raw).error == failure
