"""Ready-made DFAs for demos, testing and the project report."""
from dfa import DFA


def _ends_in_1() -> DFA:
    return DFA(["q0", "q1"], ["0", "1"], "q0", {"q1"},
               {("q0", "0"): "q0", ("q0", "1"): "q1",
                ("q1", "0"): "q0", ("q1", "1"): "q1"})


def _even_zeros() -> DFA:
    return DFA(["even", "odd"], ["0", "1"], "even", {"even"},
               {("even", "0"): "odd", ("even", "1"): "even",
                ("odd", "0"): "even", ("odd", "1"): "odd"})


def _div_by_3() -> DFA:
    # State r_k = "value read so far mod 3". Reading bit b: k -> (2k + b) mod 3.
    states = ["r0", "r1", "r2"]
    delta = {(f"r{k}", str(b)): f"r{(2 * k + b) % 3}" for k in range(3) for b in (0, 1)}
    return DFA(states, ["0", "1"], "r0", {"r0"}, delta)


def _contains_ab() -> DFA:
    return DFA(["q0", "q1", "q2"], ["a", "b"], "q0", {"q2"},
               {("q0", "a"): "q1", ("q0", "b"): "q0",
                ("q1", "a"): "q1", ("q1", "b"): "q2",
                ("q2", "a"): "q2", ("q2", "b"): "q2"})


def _identifier() -> DFA:
    # Application example: a programming-language identifier.
    # l = any letter, d = any digit. Must start with a letter. (Partial DFA.)
    return DFA(["start", "id"], ["l", "d"], "start", {"id"},
               {("start", "l"): "id", ("id", "l"): "id", ("id", "d"): "id"})


EXAMPLES = {
    "Binary strings ending in 1": _ends_in_1(),
    "Even number of 0s": _even_zeros(),
    "Binary numbers divisible by 3": _div_by_3(),
    "Strings containing 'ab'": _contains_ab(),
    "Identifier validator (l = letter, d = digit)": _identifier(),
}
