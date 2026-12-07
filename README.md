# AutomataLex: DFA → Regular Expression Converter + Lexer

An application of Finite Automata in two parts:

1. **Converter.** Design a DFA, convert it to an equivalent regular expression with the
   **State Elimination method**, watch every step, and verify the result automatically.
2. **Application: Lexical Analyser.** Every token of a small programming language
   (keywords, identifiers, numbers, strings, operators) is designed as a DFA, converted to
   a regex by the same State Elimination code, and used to tokenize real source code, the
   first phase of a compiler.

```
Token DFA ──State Elimination──► Regular expression ──► Python pattern ──► Lexer ──► Tokens
```

**Live demo:** https://automatalex.streamlit.app (update this link after you deploy)

## Run it locally

```bash
git clone https://github.com/Vibha304/automatalex.git
cd automatalex
pip install -r requirements.txt
streamlit run app.py          # web UI, opens in the browser
python cli.py                 # all examples in the terminal
python cli.py examples/ends_in_1.json --order q1 q0
python test_core.py           # automated tests
```

The diagrams are rendered in the browser, so no separate Graphviz install is needed.

## Deploy on Streamlit Community Cloud (free)

1. Push this repository to GitHub. Keep it **public**, which is simplest for the free tier.
2. Go to **https://share.streamlit.io** and sign in with your GitHub account.
   Allow Streamlit to access your repositories when asked.
3. Click **Create app**, then **Deploy a public app from GitHub** (or "Yup, I have an app").
4. Fill in:
   - **Repository:** `Vibha304/automatalex`
   - **Branch:** `main`
   - **Main file path:** `app.py`
   - **App URL:** choose a subdomain, e.g. `automatalex` → `automatalex.streamlit.app`
5. Open **Advanced settings** and choose **Python 3.12**. No secrets are needed.
6. Click **Deploy**. The first build takes 2–3 minutes while it installs `requirements.txt`.

Every `git push` to `main` redeploys the app automatically. If the app sleeps after a few
days without visitors, open the link and click **"Yes, get this app back up!"**.

**Troubleshooting**
- *ModuleNotFoundError*: check that the package is listed in `requirements.txt`.
- *File not found*: the main file path must be `app.py` exactly, at the repository root.
- Check the logs from **Manage app** (bottom-right corner of the deployed app).

## Project structure

| File | Purpose | Owner |
|---|---|---|
| `dfa.py` | DFA model: validation, simulation, useless-state pruning, JSON, diagram | Member A |
| `regex_ast.py` | Regex syntax tree with algebraic simplification rules | Member A |
| `state_elimination.py` | The conversion algorithm and step recording | Member A |
| `lexer.py` | Token DFAs, keyword trie, regex-based and DFA-based scanners | Member A |
| `app.py` | Streamlit entry point and page navigation | Member B |
| `converter_page.py` | Page 1: DFA input, diagrams, elimination steps, verification | Member B |
| `lexer_page.py` | Page 2: token definitions, tokenizer, highlighting, maximal-munch view | Member B |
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

## Application: Lexical Analyser

| Priority | Token | Token DFA → Regex | Python pattern |
|---|---|---|---|
| 1 | COMMENT (skipped) | `#c*` | `\#[^\n]*` |
| 2 | WHITESPACE (skipped) | `ww*` | `[ \t\r\n][ \t\r\n]*` |
| 3 | KEYWORD | `if+else+while+for+int+float+print+return` | `if\|else\|while\|…` |
| 4 | FLOAT | `dd*.dd*` | `[0-9][0-9]*\.[0-9][0-9]*` |
| 5 | INTEGER | `dd*` | `[0-9][0-9]*` |
| 6 | IDENTIFIER | `l(l+d)*` | `[A-Za-z_](?:[A-Za-z_]\|[0-9])*` |
| 7 | STRING | `qc*q` | `"[^"\n]*"` |
| 8 | REL_OP | `<+>+(<+>)=+(=+!)=` | `<\|>\|(?:<\|>)=\|(?:=\|!)=` |
| 9 | ASSIGN | `=` | `=` |
| 10 | ARITH_OP | `o` | `[+\-*/]` |
| 11 | DELIMITER | `p` | `[(){};,]` |

Some DFA symbols stand for a **character class** to keep the automata small:
`l` = letter or `_`, `d` = digit, `w` = whitespace, `c` = any other character,
`q` = double quote, `o` = arithmetic operator, `p` = punctuation.
The keyword DFA is built automatically as a **trie** (shared prefixes such as `i` in
`if`/`int` become shared states), and you can change the keyword list in the app.

**Scanning rules**, the same ones Lex/Flex use:
- **Maximal munch:** take the longest lexeme any token can match
  (`12.5` is one FLOAT, `iffy` is one IDENTIFIER, `<=` is one REL_OP).
- **Priority:** on a tie in length, the earlier token wins (`if` is a KEYWORD, not an IDENTIFIER).
- Unknown characters become ERROR tokens and scanning continues.

**Two independent scanners** run on every input:
- *Regex scanner:* uses the converted regexes with the `regex` package in POSIX
  (leftmost-longest) mode. Python's built-in `re` takes the first alternative that matches,
  so `<|<=` on `<=` would wrongly return `<`.
- *DFA scanner:* simulates the token DFAs directly, remembering the last accepting position.

The app shows whether both scanners produced identical tokens. That checks the whole
pipeline end to end: if a conversion were wrong, the two token streams would differ.

## Ideas to extend

- Arden's Theorem as a second method, comparing the results side by side
- DFA minimization before conversion
- A heuristic elimination order (remove the state with fewest in × out edges first)
  and a chart comparing regex length across orders
- PDF export of the steps
