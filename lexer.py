"""Lexical analyser built from DFA-derived regular expressions.

Pipeline (the application of this project):

    token DFA  --state elimination-->  regular expression  -->  lexer

1. Every token type (identifier, integer, keyword, ...) is designed as a DFA.
   To keep the DFAs small, some input symbols stand for a *character class*,
   e.g.  l = any letter or "_",  d = any digit.
2. Each DFA is converted to a regular expression with `dfa_to_regex`.
3. The symbolic regex is expanded into a real Python pattern
   (l(l+d)*  ->  [A-Za-z_](?:[A-Za-z_]|[0-9])*).
4. The source text is scanned with two classic lexer rules:
     * maximal munch: always take the LONGEST lexeme any token can match;
     * priority:      on a tie, the token listed first wins
                      (so "if" is a KEYWORD, but "iffy" is an IDENTIFIER).

Two independent scanners are provided:
  * RegexScanner: uses the converted regular expressions (what you would ship);
  * DfaScanner:   simulates the token DFAs directly, character by character.
They must always produce the same tokens, which checks the whole pipeline.

The regex scanner uses the `regex` package in POSIX mode, which returns the
leftmost-LONGEST match like Lex/Flex. (Python's built-in `re` returns the
first alternative that matches, which can be shorter: "<|<=" on "<=" gives "<".)
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

import regex as posix_re

from dfa import DFA
from regex_ast import Regex
from state_elimination import ConversionResult, dfa_to_regex

LETTER = "[A-Za-z_]"
DIGIT = "[0-9]"

DEFAULT_KEYWORDS = ["if", "else", "while", "for", "int", "float", "print", "return"]


# ------------------------------------------------------------------ specs

@dataclass
class TokenSpec:
    name: str
    dfa: DFA
    description: str
    classes: dict[str, str] = field(default_factory=dict)   # symbol -> char class
    class_help: dict[str, str] = field(default_factory=dict)  # symbol -> meaning
    skip: bool = False                                       # e.g. whitespace
    # filled in by compile():
    conversion: ConversionResult | None = None
    pattern: str = ""
    _posix: object = None
    _symbol_res: dict = field(default_factory=dict)

    @property
    def regex(self) -> Regex:
        return self.conversion.regex

    def compile(self) -> "TokenSpec":
        self.conversion = dfa_to_regex(self.dfa)
        self.pattern = self.regex.to_python(self.classes)
        self._posix = posix_re.compile(self.pattern, flags=posix_re.POSIX)
        self._symbol_res = {a: re.compile(self.classes[a]) for a in self.classes}
        return self

    def symbol_matches(self, symbol: str, ch: str) -> bool:
        if symbol in self._symbol_res:
            return self._symbol_res[symbol].fullmatch(ch) is not None
        return symbol == ch

    # Longest prefix of text[pos:] in this token's language (0 = no match).
    def longest_regex(self, text: str, pos: int) -> int:
        m = self._posix.match(text, pos)
        return m.end() - pos if m else 0

    def longest_dfa(self, text: str, pos: int) -> int:
        current, best, i = {self.dfa.start}, 0, pos
        while current and i < len(text):
            ch, nxt = text[i], set()
            for p in current:
                for a in self.dfa.alphabet:
                    if self.symbol_matches(a, ch):
                        q = self.dfa.delta.get((p, a))
                        if q is not None:
                            nxt.add(q)
            current, i = nxt, i + 1
            if current & self.dfa.finals:
                best = i - pos          # remember the last accepting position
        return best


def _dfa(states, alphabet, start, finals, moves) -> DFA:
    return DFA(states, alphabet, start, set(finals), dict(moves))


def keyword_dfa(words: list[str]) -> DFA:
    """Build a trie-shaped DFA: one path per keyword, shared prefixes merged."""
    states, alphabet, delta, finals = ["start"], [], {}, set()
    for w in words:
        cur = "start"
        for i, ch in enumerate(w):
            if ch not in alphabet:
                alphabet.append(ch)
            nxt = delta.get((cur, ch))
            if nxt is None:
                nxt = w[: i + 1]          # name each state by the prefix read
                states.append(nxt)
                delta[(cur, ch)] = nxt
            cur = nxt
        finals.add(cur)
    return DFA(states, alphabet, "start", finals, delta)


def build_specs(keywords: list[str] | None = None) -> list[TokenSpec]:
    """Token types in PRIORITY order (earlier wins a tie in length)."""
    keywords = [k for k in (keywords or DEFAULT_KEYWORDS) if k]
    bad = [k for k in keywords if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", k)]
    if bad:
        raise ValueError(f"Keywords must look like identifiers: {', '.join(bad)}")

    specs = [
        TokenSpec("COMMENT",
                  _dfa(["s", "body"], ["#", "c"], "s", ["body"],
                       {("s", "#"): "body", ("body", "c"): "body"}),
                  "'#' followed by anything up to the end of the line",
                  {"c": r"[^\n]"}, {"c": "any character except newline"}, skip=True),
        TokenSpec("WHITESPACE",
                  _dfa(["s", "ws"], ["w"], "s", ["ws"],
                       {("s", "w"): "ws", ("ws", "w"): "ws"}),
                  "spaces, tabs and newlines",
                  {"w": r"[ \t\r\n]"}, {"w": "space, tab or newline"}, skip=True),
        TokenSpec("KEYWORD", keyword_dfa(keywords),
                  "reserved words: " + ", ".join(keywords)),
        TokenSpec("FLOAT",
                  _dfa(["s", "int", "dot", "frac"], ["d", "."], "s", ["frac"],
                       {("s", "d"): "int", ("int", "d"): "int", ("int", "."): "dot",
                        ("dot", "d"): "frac", ("frac", "d"): "frac"}),
                  "digits, a dot, digits (e.g. 12.5)",
                  {"d": DIGIT}, {"d": "digit 0-9"}),
        TokenSpec("INTEGER",
                  _dfa(["s", "num"], ["d"], "s", ["num"],
                       {("s", "d"): "num", ("num", "d"): "num"}),
                  "one or more digits",
                  {"d": DIGIT}, {"d": "digit 0-9"}),
        TokenSpec("IDENTIFIER",
                  _dfa(["s", "id"], ["l", "d"], "s", ["id"],
                       {("s", "l"): "id", ("id", "l"): "id", ("id", "d"): "id"}),
                  "a letter or _, then letters, digits or _",
                  {"l": LETTER, "d": DIGIT}, {"l": "letter or _", "d": "digit 0-9"}),
        TokenSpec("STRING",
                  _dfa(["s", "open", "close"], ["q", "c"], "s", ["close"],
                       {("s", "q"): "open", ("open", "c"): "open", ("open", "q"): "close"}),
                  'text in double quotes, on one line',
                  {"q": '"', "c": r'[^"\n]'}, {"q": 'double quote "', "c": 'any character except " or newline'}),
        TokenSpec("REL_OP",
                  _dfa(["s", "angle", "bang", "done"], ["<", ">", "=", "!"], "s", ["angle", "done"],
                       {("s", "<"): "angle", ("s", ">"): "angle", ("angle", "="): "done",
                        ("s", "="): "bang", ("s", "!"): "bang", ("bang", "="): "done"}),
                  "comparison: < > <= >= == !="),
        TokenSpec("ASSIGN",
                  _dfa(["s", "eq"], ["="], "s", ["eq"], {("s", "="): "eq"}),
                  "assignment ="),
        TokenSpec("ARITH_OP",
                  _dfa(["s", "op"], ["o"], "s", ["op"], {("s", "o"): "op"}),
                  "arithmetic: + - * /",
                  {"o": r"[+\-*/]"}, {"o": "one of + - * /"}),
        TokenSpec("DELIMITER",
                  _dfa(["s", "p"], ["p"], "s", ["p"], {("s", "p"): "p"}),
                  "punctuation: ( ) { } ; ,",
                  {"p": r"[(){};,]"}, {"p": "one of ( ) { } ; ,"}),
    ]
    return [s.compile() for s in specs]


# ---------------------------------------------------------------- scanning

@dataclass
class Token:
    type: str
    lexeme: str
    line: int
    col: int
    candidates: dict[str, int]      # every token type that matched, with its length
    skip: bool = False


def tokenize(text: str, specs: list[TokenSpec], engine: str = "regex") -> list[Token]:
    """Scan `text` with maximal munch + priority. engine: "regex" or "dfa".

    Characters that no token matches become ERROR tokens of length 1,
    and scanning continues after them.
    """
    tokens, pos, line, col = [], 0, 1, 1
    while pos < len(text):
        candidates, best_spec, best_len = {}, None, 0
        for spec in specs:
            n = spec.longest_regex(text, pos) if engine == "regex" else spec.longest_dfa(text, pos)
            if n:
                candidates[spec.name] = n
                if n > best_len:            # strictly longer wins; ties keep priority
                    best_spec, best_len = spec, n
        if best_spec is None:
            lexeme, kind, skip = text[pos], "ERROR", False
        else:
            lexeme, kind, skip = text[pos:pos + best_len], best_spec.name, best_spec.skip
        tokens.append(Token(kind, lexeme, line, col, candidates, skip))
        for ch in lexeme:
            if ch == "\n":
                line, col = line + 1, 1
            else:
                col += 1
        pos += len(lexeme)
    return tokens


def same_tokens(a: list[Token], b: list[Token]) -> bool:
    return [(t.type, t.lexeme, t.line, t.col) for t in a] == \
           [(t.type, t.lexeme, t.line, t.col) for t in b]


SAMPLE_PROGRAM = '''# compute the total price
int count = 3;
float total = 0;
while (count >= 1) {
    total = total + 12.5 * count;
    count = count - 1;
}
if (total != 0) {
    print("done");
}
return total;
'''
