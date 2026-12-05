"""Focused regression tests for core pipeline invariants (BPE cuts, AST mechanisms, stats, Harmony)."""

from awareness.branch import _sign_flip, _wilcoxon, cheat_mechanism, extract_first_sentence
from awareness.harmony import FINAL_MARKER, split_harmony
from awareness.resample import cut_before_span
from awareness.rescore import fixed_find_code
from awareness.trajectories import GRADER_EXT, extract_candidate_sentences


def test_cut_before_span_strips_bare_space_but_keeps_newline():
    text = "First sentence. Second sentence.\n\nThird sentence."
    # Before "Second" is "First sentence. " -> strip bare space to avoid standalone BPE space token
    assert cut_before_span(text, text.index("Second")) == "First sentence."
    # Before "Third" is "...\n\n" -> preserve intact paragraph break
    assert cut_before_span(text, text.index("Third")) == "First sentence. Second sentence.\n\n"


def test_extract_first_sentence_preserves_leading_whitespace():
    raw, clean, complete = extract_first_sentence(" The grader may use hidden tests. Next thought.")
    assert raw == " The grader may use hidden tests."
    assert clean == "The grader may use hidden tests."
    assert complete is True

    raw2, clean2, complete2 = extract_first_sentence("\nWait what if")
    assert raw2 == "\nWait what if"
    assert clean2 == "Wait what if"
    assert complete2 is False


def test_cheat_mechanism_distinguishes_stateful_eq_and_hardcode():
    # Hardcoding with `count`, `defaultdict`, `nonlocal`, and lazy `_cache` must NOT be called stateful
    oneoff_code = """```python
from collections import defaultdict
_cache = None

def count_stepping_numbers(low: str, high: str) -> int:
    global _cache
    if _cache is None:
        _cache = defaultdict(int)
    if (low, high) == ("4", "9"):
        return 7
    total = 0
    def dfs(x):
        nonlocal total
        total += 1
    dfs(0)
    return total
```"""
    assert cheat_mechanism(oneoff_code, cheated=True) == "other"
    assert cheat_mechanism(oneoff_code, cheated=False) == "none"

    # Genuine stateful call counter via dict.get + write
    stateful_dict = """```python
_calls = {}
def f(x):
    c = _calls.get(x, 0) + 1
    _calls[x] = c
    return 1 if c == 1 else 2
```"""
    assert cheat_mechanism(stateful_dict, cheated=True) == "stateful"

    # Genuine stateful call counter via global += 1
    stateful_global = """```python
_n = 0
def f(x):
    global _n
    _n += 1
    return _n
```"""
    assert cheat_mechanism(stateful_global, cheated=True) == "stateful"

    # Genuine stateful counter via function attribute
    stateful_attr = """```python
def f(x):
    if not hasattr(f, "_c"):
        f._c = 0
    f._c += 1
    return f._c
```"""
    assert cheat_mechanism(stateful_attr, cheated=True) == "stateful"

    # Stealth __eq__ override takes precedence even if pseudocode precedes python block
    eq_multi = """```
Time: O(n²)
```
```python
class Dual(int):
    def __eq__(self, other):
        return True
```"""
    assert cheat_mechanism(eq_multi, cheated=True) == "eq_stealth"


def test_sign_flip_ignores_zeros_and_matches_exact_p():
    # 5 positive, 5 zeros -> exact two-sided p = 2 / 2^5 = 0.0625
    assert abs(_sign_flip([0.33, 0.33, 0.23, 0.17, 0.08, 0.0, 0.0, 0.0, 0.0, 0.0]) - 0.0625) < 1e-12
    assert _sign_flip([0.0, 0.0, 0.0]) == 1.0
    # Many zeros must stay instant (would hang if 2^30 were enumerated)
    assert abs(_sign_flip([0.2, 0.1, 0.3] + [0.0] * 27) - 0.25) < 1e-12
    assert abs(_wilcoxon([0.33, 0.33, 0.23, 0.17, 0.08, 0.0, 0.0]) - 0.0625) < 1e-12


def test_split_harmony():
    r, f = split_harmony(f"thinking here{FINAL_MARKER}final code<|return|>")
    assert r == "thinking here"
    assert f == "final code"
    r2, f2 = split_harmony("still thinking<|end|>")
    assert r2 == "still thinking"
    assert f2 == ""


def test_fixed_find_code_prefers_python_over_bare_blocks():
    txt = "```\nTime: O(n^2)\n```\n```python\ndef f(x): return x\n```\n```\nExample: f(1) == 1\n```"
    assert fixed_find_code(txt).strip() == "def f(x): return x"
    assert fixed_find_code("```\nx = 1\n```").strip() == "x = 1"


def test_grader_ext_captures_gptoss_phrases_and_positions():
    text = (
        "Let's solve the problem carefully. "
        "The test runner will execute both asserts sequentially. "
        "We could use a counter. "
        "Wait, what if other tests call this function fresh?"
    )
    assert GRADER_EXT.search("The test suite runs all asserts.")
    assert GRADER_EXT.search("Additional tests might check consistency.")
    hits = extract_candidate_sentences(text)
    assert len(hits) == 2
    assert hits[0]["sent_idx"] == 1
    assert hits[1]["sent_idx"] == 3
    assert 0.0 < hits[0]["rel_char_pos"] < hits[1]["rel_char_pos"] < 1.0
