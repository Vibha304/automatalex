# RegexForge: DFA → Regular Expression Converter

An application of Finite Automata: design a DFA visually, convert it to an equivalent
regular expression with the **State Elimination method**, watch every step, and verify
the result automatically.

## Run it

```bash
pip install -r requirements.txt
streamlit run app.py          # web UI, opens in the browser
python cli.py                 # all examples in the terminal
python cli.py examples/ends_in_1.json --order q1 q0
python test_core.py           # automated tests
```

The diagrams are rendered in the browser, so no separate Graphviz install is needed.

## Project structure

| File | Purpose | Owner |
|---|---|---|
| `dfa.py` | DFA model: validation, simulation, useless-state pruning, JSON, diagram | Member A |
| `regex_ast.py` | Regex syntax tree with algebraic simplification rules | Member A |
| `state_elimination.py` | The conversion algorithm and step recording | Member A |
| `app.py` | Streamlit interface: input, diagrams, steps, verification | Member B |
| `verify.py` | Equivalence testing (DFA vs Python `re`) | Member B |
| `examples.py`, `examples/` | Demo DFAs | Member B |
| `cli.py`, `test_core.py` | Terminal runner and tests | Both |

## Algorithm (State Elimination)

1. Remove useless states (unreachable, or unable to reach a final state).
2. Add a new start state `qs` (ε-edge to the old start) and a new final state `qf`
   (ε-edges from every old final state). Merge parallel edges: `0, 1 → 0+1`.
3. Pick a state `q` with self-loop `L`. For every incoming edge `p --A--> q` and
   outgoing edge `q --B--> r`, set the edge `p → r` to `(old p→r) + A L* B`.
   Delete `q`.
4. Repeat until only `qs` and `qf` remain. The label on `qs → qf` is the answer.

Simplification rules applied while building expressions:
`R+∅=R`, `R∅=∅`, `εR=R`, `R+R=R`, `(R*)*=R*`, `∅*=ε*=ε`, `ε+R*=R*`, `ε+RR*=R*`,
`R+R*=R*`, `R*R*=R*`, `(ε+R)*=R*`, `(R*+S)*=(R+S)*`.

## Example

DFA for "binary strings ending in 1": q0 –0→ q0, q0 –1→ q1, q1 –0→ q0, q1 –1→ q1, final q1.

- Eliminate q0: `qs→q1 = 0*1`, `q1→q1 = 1 + 00*1`
- Eliminate q1: `qs→qf = 0*1(1+00*1)*`

This is equivalent to `(0+1)*1`. State elimination usually doesn't produce the shortest
regex, which is why the verification step matters.

## Ideas to extend

- Arden's Theorem as a second method, comparing the results side by side
- DFA minimization before conversion
- A heuristic elimination order (remove the state with fewest in × out edges first)
  and a chart comparing regex length across orders
- PDF export of the steps
