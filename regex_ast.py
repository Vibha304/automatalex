"""Regular-expression syntax tree with simplifying constructors.

Display notation (textbook style):
    R + S   union          RS   concatenation       R*   Kleene star
    ε       empty string   ∅    empty language

Always build expressions through the helper functions `union`, `concat`
and `star` (never the classes directly). The helpers apply algebraic
simplification rules as they build, so expressions stay short:

    R + ∅ = R          R∅ = ∅            εR = R
    R + R = R          (R*)* = R*        ∅* = ε* = ε
    ε + R* = R*        ε + RR* = R*      R + R* = R*
    R*R* = R*          (ε + R)* = R*     (R* + S)* = (R + S)*
"""
from __future__ import annotations

import re

# Precedence levels: higher binds tighter.
UNION_PREC, CONCAT_PREC, STAR_PREC, ATOM_PREC = 1, 2, 3, 4


class Regex:
    prec = ATOM_PREC

    def to_str(self) -> str:  # textbook notation
        raise NotImplementedError

    def to_python(self, classes: dict[str, str] | None = None) -> str:
        """Python `re` syntax. `classes` maps a symbol to a character-class
        pattern, e.g. {"d": "[0-9]"}; other symbols are matched literally."""
        raise NotImplementedError

    def __str__(self) -> str:
        return self.to_str()

    def __repr__(self) -> str:
        return f"Regex({self.to_str()!r})"

    def __eq__(self, other) -> bool:
        return isinstance(other, Regex) and self.to_str() == other.to_str()

    def __hash__(self) -> int:
        return hash(self.to_str())


class EmptySet(Regex):
    def to_str(self):
        return "∅"

    def to_python(self, classes=None):
        return "(?!)"  # matches nothing


class Epsilon(Regex):
    def to_str(self):
        return "ε"

    def to_python(self, classes=None):
        return ""


class Symbol(Regex):
    def __init__(self, ch: str):
        self.ch = ch

    def to_str(self):
        return self.ch

    def to_python(self, classes=None):
        if classes and self.ch in classes:
            return classes[self.ch]
        return re.escape(self.ch)


class Union(Regex):
    prec = UNION_PREC

    def __init__(self, parts):
        self.parts = tuple(parts)

    def to_str(self):
        return "+".join(_wrap(p, UNION_PREC) for p in self.parts)

    def to_python(self, classes=None):
        return "|".join(_wrap_py(p, UNION_PREC, classes) for p in self.parts)


class Concat(Regex):
    prec = CONCAT_PREC

    def __init__(self, parts):
        self.parts = tuple(parts)

    def to_str(self):
        return "".join(_wrap(p, CONCAT_PREC) for p in self.parts)

    def to_python(self, classes=None):
        return "".join(_wrap_py(p, CONCAT_PREC, classes) for p in self.parts)


class Star(Regex):
    prec = STAR_PREC

    def __init__(self, inner: Regex):
        self.inner = inner

    def to_str(self):
        return _wrap(self.inner, ATOM_PREC) + "*"

    def to_python(self, classes=None):
        return _wrap_py(self.inner, ATOM_PREC, classes) + "*"


def _wrap(r: Regex, needed: int) -> str:
    s = r.to_str()
    return f"({s})" if r.prec < needed else s


def _wrap_py(r: Regex, needed: int, classes=None) -> str:
    s = r.to_python(classes)
    return f"(?:{s})" if r.prec < needed else s


EMPTY = EmptySet()
EPS = Epsilon()


def sym(ch: str) -> Regex:
    return Symbol(ch)


# ---------------------------------------------------------------- builders

def union(*rs: Regex) -> Regex:
    parts: list[Regex] = []
    for r in rs:
        if isinstance(r, EmptySet):
            continue                      # R + ∅ = R
        parts.extend(r.parts if isinstance(r, Union) else [r])

    parts = _dedupe(parts)               # R + R = R

    # R + R* = R*   (R is already contained in R*)
    starred = {p.inner for p in parts if isinstance(p, Star)}
    parts = [p for p in parts if p not in starred]

    if any(isinstance(p, Epsilon) for p in parts):
        if any(isinstance(p, Star) for p in parts):
            # ε + R* = R*
            parts = [p for p in parts if not isinstance(p, Epsilon)]
        else:
            # ε + RR* = R*   and   ε + R*R = R*
            for i, p in enumerate(parts):
                s = _plus_as_star(p)
                if s is not None:
                    parts = [q for q in parts[:i] + [s] + parts[i + 1:]
                             if not isinstance(q, Epsilon)]
                    parts = _dedupe(parts)
                    break

    if not parts:
        return EMPTY
    if len(parts) == 1:
        return parts[0]
    return Union(parts)


def concat(*rs: Regex) -> Regex:
    parts: list[Regex] = []
    for r in rs:
        if isinstance(r, EmptySet):
            return EMPTY                  # R∅ = ∅
        if isinstance(r, Epsilon):
            continue                      # εR = R
        parts.extend(r.parts if isinstance(r, Concat) else [r])

    merged: list[Regex] = []
    for p in parts:
        if merged and isinstance(p, Star) and p == merged[-1]:
            continue                      # R*R* = R*
        merged.append(p)

    if not merged:
        return EPS
    if len(merged) == 1:
        return merged[0]
    return Concat(merged)


def star(r: Regex) -> Regex:
    if isinstance(r, (EmptySet, Epsilon)):
        return EPS                        # ∅* = ε* = ε
    if isinstance(r, Star):
        return r                          # (R*)* = R*
    if isinstance(r, Union):
        # (ε + R)* = R*    and    (R* + S)* = (R + S)*
        inner = [p.inner if isinstance(p, Star) else p
                 for p in r.parts if not isinstance(p, Epsilon)]
        simpler = union(*inner)
        if simpler != r:
            return star(simpler)
    return Star(r)


def _dedupe(parts: list[Regex]) -> list[Regex]:
    seen, out = set(), []
    for p in parts:
        if p not in seen:
            seen.add(p)
            out.append(p)
    return out


def _plus_as_star(r: Regex):
    """If r is RR* or R*R, return R*; otherwise None."""
    if isinstance(r, Concat) and len(r.parts) >= 2:
        last, first = r.parts[-1], r.parts[0]
        if isinstance(last, Star) and concat(*r.parts[:-1]) == last.inner:
            return last
        if isinstance(first, Star) and concat(*r.parts[1:]) == first.inner:
            return first
    return None
