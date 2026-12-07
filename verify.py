"""Check that a DFA and a regular expression accept exactly the same strings.

Every string up to a certain length is tested exhaustively, then random
longer strings are added. Each string is run through the DFA and through
Python's `re.fullmatch` with the converted pattern; any disagreement is
reported as a mismatch.
"""
from __future__ import annotations

import random
import re
from dataclasses import dataclass, field
from itertools import product

from dfa import DFA
from regex_ast import Regex


@dataclass
class VerificationReport:
    python_pattern: str
    tested: int
    accepted: int
    exhaustive_up_to: int
    mismatches: list[tuple[str, bool, bool]] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.mismatches


def verify(dfa: DFA, regex: Regex, max_len: int = 10, random_samples: int = 300,
           random_max_len: int = 20, seed: int = 42, cap: int = 20000) -> VerificationReport:
    pattern_src = regex.to_python()
    pattern = re.compile(pattern_src)
    k = len(dfa.alphabet)

    # Largest length L such that all strings of length ≤ L fit within `cap`.
    L, total = 0, 1
    while L < max_len and total + k ** (L + 1) <= cap:
        L += 1
        total += k ** L

    words: list[str] = []
    for n in range(L + 1):
        words.extend("".join(t) for t in product(dfa.alphabet, repeat=n))

    rng = random.Random(seed)
    if random_max_len > L:
        for _ in range(random_samples):
            n = rng.randint(L + 1, random_max_len)
            words.append("".join(rng.choice(dfa.alphabet) for _ in range(n)))

    report = VerificationReport(pattern_src, 0, 0, L)
    for w in words:
        d = dfa.accepts(w)
        r = pattern.fullmatch(w) is not None
        report.tested += 1
        report.accepted += d
        if d != r:
            report.mismatches.append((w, d, r))
    return report
