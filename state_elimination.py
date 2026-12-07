"""DFA → regular expression using the State Elimination method.

Algorithm
---------
1. (Optional) drop useless states: unreachable from the start state, or
   unable to reach any final state. They never contribute to the language.
2. Build a generalised NFA (GNFA) whose edges carry regular expressions:
     * new start state  qs  with  qs --ε--> old start
     * new final state  qf  with  f  --ε--> qf  for every old final state f
     * parallel DFA edges are merged with union (0, 1  ->  0+1)
3. Eliminate the original states one by one. For a state q with
     self-loop L,  incoming edge p --A--> q,  outgoing edge q --B--> r,
   replace the path through q with
     p --(old p→r) + A L* B--> r
4. When only qs and qf remain, the label on qs → qf is the answer.

Every intermediate GNFA is recorded as a Step so the UI can replay them.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from dfa import DFA
from regex_ast import EMPTY, EPS, ATOM_PREC, Regex, EmptySet, concat, star, sym, union

Edges = dict[tuple[str, str], Regex]


@dataclass
class Step:
    title: str
    nodes: list[str]                  # states still present (incl. qs, qf)
    edges: Edges                      # snapshot of the GNFA after this step
    lines: list[str] = field(default_factory=list)   # explanation
    changed: set[tuple[str, str]] = field(default_factory=set)
    eliminated: str | None = None


@dataclass
class ConversionResult:
    regex: Regex
    steps: list[Step]
    start_name: str
    final_name: str
    removed_useless: list[str]
    order: list[str]


def _fresh(name: str, taken: set[str]) -> str:
    while name in taken:
        name += "'"
    return name


def _show(r: Regex) -> str:
    s = r.to_str()
    return s if r.prec >= ATOM_PREC else f"({s})"


def dfa_to_regex(dfa: DFA, order: list[str] | None = None,
                 prune: bool = True) -> ConversionResult:
    taken = set(dfa.states)
    qs, qf = _fresh("qs", taken), _fresh("qf", taken)

    keep = dfa.useful_states() if prune else set(dfa.states)
    removed = [s for s in dfa.states if s not in keep]

    # Elimination order: user's order first, then any remaining states.
    order = [s for s in (order or []) if s in keep]
    order += [s for s in dfa.states if s in keep and s not in order]

    if dfa.start not in keep:
        # No final state is reachable: the language is empty.
        step = Step("Language is empty", [qs, qf], {},
                    ["No final state is reachable from the start state, so L = ∅."])
        return ConversionResult(EMPTY, [step], qs, qf, removed, [])

    edges: Edges = {}

    def add(p: str, q: str, r: Regex) -> None:
        edges[(p, q)] = union(edges.get((p, q), EMPTY), r)

    add(qs, dfa.start, EPS)
    for f in dfa.states:
        if f in dfa.finals and f in keep:
            add(f, qf, EPS)
    for p in dfa.states:            # deterministic order for stable output
        for a in dfa.alphabet:
            q = dfa.delta.get((p, a))
            if q is not None and p in keep and q in keep:
                add(p, q, sym(a))

    nodes = [qs] + [s for s in dfa.states if s in keep] + [qf]
    intro = [f"Added new start state {qs} with ε-edge to {dfa.start}.",
             f"Added new final state {qf} with ε-edges from: "
             + ", ".join(s for s in dfa.states if s in dfa.finals and s in keep) + "."]
    if removed:
        intro.append("Removed useless states (unreachable or dead): " + ", ".join(removed) + ".")
    intro.append("Merged parallel edges into unions.")
    steps = [Step("Initial GNFA", list(nodes), dict(edges), intro)]

    for q in order:
        loop = edges.pop((q, q), EMPTY)
        ins = [(p, r) for (p, x), r in edges.items() if x == q]
        outs = [(x, r) for (p, x), r in edges.items() if p == q]
        for p, _ in ins:
            del edges[(p, q)]
        for x, _ in outs:
            del edges[(q, x)]

        loop_txt = "∅ (no self-loop, so L* = ε)" if isinstance(loop, EmptySet) else loop.to_str()
        lines = [f"Self-loop on {q}: L = {loop_txt}",
                 f"Incoming: {', '.join(p for p, _ in ins) or 'none'}   "
                 f"Outgoing: {', '.join(x for x, _ in outs) or 'none'}"]
        changed = set()
        for p, a in ins:
            for r, b in outs:
                through = concat(a, star(loop), b)
                old = edges.get((p, r), EMPTY)
                new = union(old, through)
                edges[(p, r)] = new
                changed.add((p, r))
                raw = _show(a) + (f"{_show(loop)}*" if not isinstance(loop, EmptySet) else "") + _show(b)
                prefix = "" if isinstance(old, EmptySet) else f"{old.to_str()}  +  "
                lines.append(f"{p} → {r}:  {prefix}{raw}   ⇒   {new.to_str()}")
        if not ins or not outs:
            lines.append("No path passes through this state, so it is simply removed.")

        nodes.remove(q)
        steps.append(Step(f"Eliminate {q}", list(nodes), dict(edges), lines, changed, q))

    result = edges.get((qs, qf), EMPTY)
    return ConversionResult(result, steps, qs, qf, removed, order)


# ----------------------------------------------------------- presentation

def gnfa_to_dot(step: Step, qs: str, qf: str) -> str:
    out = ["digraph GNFA {", "  rankdir=LR;", '  node [shape=circle, fontname="Helvetica"];',
           '  edge [fontname="Helvetica"];']
    for n in step.nodes:
        if n == qs:
            out.append(f'  "{n}" [shape=circle, style=filled, fillcolor="#dbeafe"];')
        elif n == qf:
            out.append(f'  "{n}" [shape=doublecircle, style=filled, fillcolor="#dcfce7"];')
        else:
            out.append(f'  "{n}";')
    for (p, q), r in step.edges.items():
        style = ', color="#dc2626", fontcolor="#dc2626", penwidth=2' if (p, q) in step.changed else ""
        out.append(f'  "{p}" -> "{q}" [label="{r.to_str()}"{style}];')
    out.append("}")
    return "\n".join(out)


def steps_to_markdown(dfa: DFA, res: ConversionResult) -> str:
    md = ["# DFA to Regular Expression — State Elimination", "",
          f"- States: {', '.join(dfa.states)}",
          f"- Alphabet: {', '.join(dfa.alphabet)}",
          f"- Start: {dfa.start}",
          f"- Final: {', '.join(s for s in dfa.states if s in dfa.finals)}",
          f"- Elimination order: {', '.join(res.order) or '—'}", ""]
    for i, s in enumerate(res.steps):
        md.append(f"## Step {i}: {s.title}")
        md.extend(f"- {line}" for line in s.lines)
        md.append("")
        md.append("Edges after this step:")
        md.extend(f"- {p} → {q}: `{r}`" for (p, q), r in s.edges.items())
        md.append("")
    md.append(f"## Result\n\n`{res.regex}`")
    return "\n".join(md)
