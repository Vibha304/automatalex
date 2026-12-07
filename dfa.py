"""DFA model: definition, validation, simulation, pruning and Graphviz output.

A DFA may be *partial*: a missing transition means the string is rejected
(it goes to an implicit dead state).

JSON format used by from_dict / to_dict:
{
  "states": ["q0", "q1"],
  "alphabet": ["0", "1"],
  "start": "q0",
  "finals": ["q1"],
  "transitions": {"q0": {"0": "q0", "1": "q1"},
                  "q1": {"0": "q0", "1": "q1"}}
}
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field

# Characters that would clash with regex notation or Graphviz labels.
RESERVED_SYMBOLS = set('+*()|,"\\ εø∅')


@dataclass
class DFA:
    states: list[str]
    alphabet: list[str]
    start: str
    finals: set[str]
    delta: dict[tuple[str, str], str] = field(default_factory=dict)

    # ------------------------------------------------------------ checks
    def validate(self) -> list[str]:
        """Return a list of human-readable problems (empty list = valid)."""
        errors = []
        if not self.states:
            errors.append("Define at least one state.")
        if len(set(self.states)) != len(self.states):
            errors.append("State names must be unique.")
        for s in self.states:
            if not s or '"' in s or "\\" in s:
                errors.append(f"Invalid state name: {s!r}.")
        if not self.alphabet:
            errors.append("Define at least one input symbol.")
        if len(set(self.alphabet)) != len(self.alphabet):
            errors.append("Input symbols must be unique.")
        for a in self.alphabet:
            if len(a) != 1:
                errors.append(f"Symbol {a!r} must be a single character.")
            elif a in RESERVED_SYMBOLS:
                errors.append(f"Symbol {a!r} is reserved for regex notation; use another character.")
        if self.start not in self.states:
            errors.append("The start state must be one of the states.")
        for f in self.finals:
            if f not in self.states:
                errors.append(f"Final state {f!r} is not in the list of states.")
        for (p, a), q in self.delta.items():
            if p not in self.states or q not in self.states:
                errors.append(f"Transition δ({p}, {a}) = {q} uses an unknown state.")
            if a not in self.alphabet:
                errors.append(f"Transition δ({p}, {a}) uses an unknown symbol.")
        return errors

    def is_complete(self) -> bool:
        return all((p, a) in self.delta for p in self.states for a in self.alphabet)

    # -------------------------------------------------------- simulation
    def accepts(self, word: str) -> bool:
        q = self.start
        for ch in word:
            q = self.delta.get((q, ch))
            if q is None:
                return False
        return q in self.finals

    def trace(self, word: str) -> list[str]:
        """States visited while reading `word` (stops early on a missing move)."""
        path, q = [self.start], self.start
        for ch in word:
            q = self.delta.get((q, ch))
            if q is None:
                path.append("∅ (dead)")
                break
            path.append(q)
        return path

    # ----------------------------------------------------------- pruning
    def reachable_states(self) -> set[str]:
        seen, todo = {self.start}, deque([self.start])
        while todo:
            p = todo.popleft()
            for a in self.alphabet:
                q = self.delta.get((p, a))
                if q is not None and q not in seen:
                    seen.add(q)
                    todo.append(q)
        return seen

    def productive_states(self) -> set[str]:
        """States from which some final state can be reached."""
        reverse: dict[str, set[str]] = {s: set() for s in self.states}
        for (p, _), q in self.delta.items():
            reverse[q].add(p)
        seen, todo = set(self.finals), deque(self.finals)
        while todo:
            q = todo.popleft()
            for p in reverse[q]:
                if p not in seen:
                    seen.add(p)
                    todo.append(p)
        return seen

    def useful_states(self) -> set[str]:
        return self.reachable_states() & self.productive_states()

    # ---------------------------------------------------- serialisation
    @classmethod
    def from_dict(cls, d: dict) -> "DFA":
        delta = {}
        for p, row in d.get("transitions", {}).items():
            for a, q in row.items():
                if q not in (None, "", "-"):
                    delta[(p, a)] = q
        return cls(states=list(d["states"]), alphabet=list(d["alphabet"]),
                   start=d["start"], finals=set(d.get("finals", [])), delta=delta)

    def to_dict(self) -> dict:
        return {
            "states": self.states,
            "alphabet": self.alphabet,
            "start": self.start,
            "finals": [s for s in self.states if s in self.finals],
            "transitions": {p: {a: self.delta[(p, a)] for a in self.alphabet
                                if (p, a) in self.delta}
                            for p in self.states},
        }

    def to_dot(self) -> str:
        lines = ["digraph DFA {", "  rankdir=LR;", '  node [shape=circle, fontname="Helvetica"];',
                 '  edge [fontname="Helvetica"];', '  __start [shape=point, width=0.15];']
        for s in self.states:
            shape = "doublecircle" if s in self.finals else "circle"
            lines.append(f'  "{s}" [shape={shape}];')
        lines.append(f'  __start -> "{self.start}";')
        grouped: dict[tuple[str, str], list[str]] = {}
        for (p, a), q in self.delta.items():
            grouped.setdefault((p, q), []).append(a)
        for (p, q), syms in grouped.items():
            syms.sort(key=self.alphabet.index)
            lines.append(f'  "{p}" -> "{q}" [label="{",".join(syms)}"];')
        lines.append("}")
        return "\n".join(lines)
