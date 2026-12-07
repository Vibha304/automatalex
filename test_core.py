"""Automated tests. Run with:  python test_core.py   (or: pytest)"""
import itertools
import random

from dfa import DFA
from examples import EXAMPLES
from regex_ast import EMPTY, EPS, concat, star, sym, union
from state_elimination import dfa_to_regex
from verify import verify


def test_simplification_rules():
    a, b = sym("a"), sym("b")
    assert union(a, EMPTY) == a                       # R + ∅ = R
    assert concat(a, EMPTY) == EMPTY                  # R∅ = ∅
    assert concat(EPS, a) == a                        # εR = R
    assert union(a, a) == a                           # R + R = R
    assert star(star(a)) == star(a)                   # (R*)* = R*
    assert star(EMPTY) == EPS and star(EPS) == EPS
    assert union(EPS, star(a)) == star(a)             # ε + R* = R*
    assert union(EPS, concat(a, star(a))) == star(a)  # ε + RR* = R*
    assert star(union(EPS, a)) == star(a)             # (ε + R)* = R*
    assert str(concat(union(a, b), star(a))) == "(a+b)a*"


def test_textbook_example():
    res = dfa_to_regex(EXAMPLES["Binary strings ending in 1"])
    assert str(res.regex) == "0*1(1+00*1)*"


def test_all_examples_verify():
    for name, dfa in EXAMPLES.items():
        res = dfa_to_regex(dfa)
        assert verify(dfa, res.regex).ok, name


def test_every_elimination_order_is_correct():
    dfa = EXAMPLES["Binary numbers divisible by 3"]
    for order in itertools.permutations(dfa.states):
        res = dfa_to_regex(dfa, list(order))
        assert verify(dfa, res.regex).ok, order


def test_empty_language_and_useless_states():
    dfa = DFA(["a", "b", "x"], ["0"], "a", {"x"}, {("a", "0"): "b", ("b", "0"): "a"})
    res = dfa_to_regex(dfa)
    assert res.regex == EMPTY and verify(dfa, res.regex).ok


def test_random_dfas():
    rng = random.Random(7)
    for _ in range(300):
        n = rng.randint(1, 5)
        states = [f"q{i}" for i in range(n)]
        alphabet = ["a", "b", "c"][: rng.randint(1, 3)]
        delta = {(p, c): rng.choice(states) for p in states for c in alphabet if rng.random() < 0.85}
        finals = {s for s in states if rng.random() < 0.4}
        dfa = DFA(states, alphabet, "q0", finals, delta)
        res = dfa_to_regex(dfa, prune=rng.random() < 0.5)
        rep = verify(dfa, res.regex, max_len=7, random_samples=50, random_max_len=12)
        assert rep.ok, (dfa.to_dict(), str(res.regex), rep.mismatches[:3])


def test_lexer_rules():
    from lexer import SAMPLE_PROGRAM, build_specs, same_tokens, tokenize
    specs = build_specs()

    def kinds(src):
        return [(t.type, t.lexeme) for t in tokenize(src, specs) if not t.skip]

    assert kinds("iffy if") == [("IDENTIFIER", "iffy"), ("KEYWORD", "if")]      # longest, then priority
    assert kinds("a==b") == [("IDENTIFIER", "a"), ("REL_OP", "=="), ("IDENTIFIER", "b")]
    assert kinds("x<=12.5") == [("IDENTIFIER", "x"), ("REL_OP", "<="), ("FLOAT", "12.5")]
    assert kinds("12.") == [("INTEGER", "12"), ("ERROR", ".")]
    assert kinds('print("hi")') == [("KEYWORD", "print"), ("DELIMITER", "("),
                                    ("STRING", '"hi"'), ("DELIMITER", ")")]
    for src in [SAMPLE_PROGRAM, "iffy if a==b x<=12.5 12. @ # c\n\"s\" !"]:
        assert same_tokens(tokenize(src, specs, "regex"), tokenize(src, specs, "dfa"))
    # prefix keywords need leftmost-longest matching
    specs2 = build_specs(["do", "double"])
    assert [(t.type, t.lexeme) for t in tokenize("double do", specs2) if not t.skip] == \
           [("KEYWORD", "double"), ("KEYWORD", "do")]


def test_token_regexes_match_their_dfas():
    from lexer import build_specs
    for spec in build_specs():
        assert verify(spec.dfa, spec.regex, max_len=7).ok, spec.name


if __name__ == "__main__":
    for fn in [v for k, v in dict(globals()).items() if k.startswith("test_")]:
        fn()
        print(f"PASS  {fn.__name__}")
    print("All tests passed.")
