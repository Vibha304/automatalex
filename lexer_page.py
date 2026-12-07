"""Page 2: Application: a lexical analyser built from DFA-derived regexes."""
import html

import pandas as pd
import streamlit as st

from lexer import DEFAULT_KEYWORDS, SAMPLE_PROGRAM, build_specs, same_tokens, tokenize
from state_elimination import gnfa_to_dot

COLORS = {
    "KEYWORD": "#7c3aed", "IDENTIFIER": "#0f172a", "INTEGER": "#b45309", "FLOAT": "#b45309",
    "STRING": "#15803d", "REL_OP": "#dc2626", "ASSIGN": "#dc2626", "ARITH_OP": "#dc2626",
    "DELIMITER": "#475569", "COMMENT": "#94a3b8", "WHITESPACE": "#0f172a", "ERROR": "#ffffff",
}

st.title("Application: Lexical Analyser")
st.caption("Each token type is designed as a DFA, converted to a regular expression by State "
           "Elimination, and the regexes are used to break source code into tokens, the first "
           "phase of a compiler.")

st.markdown("**Pipeline:** Token DFA ➜ State Elimination ➜ Regular expression ➜ Python pattern ➜ Lexer")

# ------------------------------------------------------------- settings
with st.sidebar:
    st.header("Lexer settings")
    kw_text = st.text_input("Keywords (comma-separated)", ", ".join(DEFAULT_KEYWORDS))
    show_skipped = st.checkbox("Show whitespace and comments in the token table", value=False)
    engine = st.radio("Scanner used for the results",
                      ["Regex (converted expressions)", "DFA (direct simulation)"],
                      help="Both are always run and compared; this only picks which output is shown.")

try:
    specs = build_specs([k.strip() for k in kw_text.split(",") if k.strip()])
except ValueError as exc:
    st.error(str(exc))
    st.stop()

# ------------------------------------------------------ 1. token definitions
st.header("1 · Token definitions")
st.caption("Listed in priority order. A token earlier in the list wins when two tokens match "
           "the same length, which is why `if` is a KEYWORD and not an IDENTIFIER.")

rows = []
for i, s in enumerate(specs, 1):
    rows.append({"Priority": i, "Token": s.name, "Meaning": s.description,
                 "DFA states": len(s.dfa.states), "Regex (from DFA)": s.regex.to_str(),
                 "Python pattern": s.pattern, "Skipped": "yes" if s.skip else ""})
st.dataframe(pd.DataFrame(rows), hide_index=True)

st.caption("Symbols that stand for a character class: "
           + " · ".join(sorted({f"`{a}` = {h}" for s in specs for a, h in s.class_help.items()})))

st.subheader("Inspect a token")
pick = st.selectbox("Token type", [s.name for s in specs], index=[s.name for s in specs].index("IDENTIFIER"))
spec = next(s for s in specs if s.name == pick)
c1, c2 = st.columns(2)
with c1:
    st.markdown("**Token DFA**")
    st.graphviz_chart(spec.dfa.to_dot())
    if spec.class_help:
        st.caption(" · ".join(f"`{a}` = {h}" for a, h in spec.class_help.items()))
with c2:
    st.markdown("**Converted regular expression**")
    st.code(spec.regex.to_str(), language=None)
    st.markdown("**Expanded Python pattern**")
    st.code(spec.pattern, language="regex")
with st.expander(f"State elimination steps for {pick}"):
    conv = spec.conversion
    for i, step in enumerate(conv.steps):
        st.markdown(f"**Step {i}: {step.title}**")
        g, t = st.columns([3, 2])
        with g:
            st.graphviz_chart(gnfa_to_dot(step, conv.start_name, conv.final_name))
        with t:
            for line in step.lines:
                st.markdown(f"- `{line}`" if "⇒" in line else f"- {line}")

# ----------------------------------------------------------- 2. tokenize
st.divider()
st.header("2 · Tokenize source code")
source = st.text_area("Source code", SAMPLE_PROGRAM, height=260)

regex_tokens = tokenize(source, specs, "regex")
dfa_tokens = tokenize(source, specs, "dfa")
tokens = regex_tokens if engine.startswith("Regex") else dfa_tokens
visible = [t for t in tokens if show_skipped or not t.skip]
errors = [t for t in tokens if t.type == "ERROR"]

m1, m2, m3, m4 = st.columns(4)
m1.metric("Characters", len(source))
m2.metric("Tokens (excluding skipped)", sum(1 for t in tokens if not t.skip))
m3.metric("Lexical errors", len(errors))
m4.metric("Regex scanner = DFA scanner?", "✅ Yes" if same_tokens(regex_tokens, dfa_tokens) else "❌ No")

if errors:
    st.warning("Unrecognised characters: " + ", ".join(
        f"`{html.escape(t.lexeme)}` at line {t.line}, col {t.col}" for t in errors[:10]))

st.subheader("Highlighted source")
spans = []
for t in tokens:
    text = html.escape(t.lexeme)
    if t.type == "ERROR":
        spans.append(f'<span title="ERROR" style="background:#dc2626;color:#fff;border-radius:3px">{text}</span>')
    elif t.type == "WHITESPACE":
        spans.append(text)
    else:
        weight = "600" if t.type == "KEYWORD" else "400"
        style = f"color:{COLORS.get(t.type, '#0f172a')};font-weight:{weight}"
        if t.type == "COMMENT":
            style += ";font-style:italic"
        spans.append(f'<span title="{t.type}" style="{style}">{text}</span>')
st.html('<pre style="background:#f8fafc;border:1px solid #e2e8f0;border-radius:8px;'
        'padding:12px;font-size:14px;line-height:1.5;white-space:pre-wrap;'
        'font-family:ui-monospace,Consolas,monospace;margin:0">'
        + "".join(spans) + "</pre>")
st.caption("Hover over a word to see its token type. Red highlight = lexical error.")

st.subheader("Token stream")
table = pd.DataFrame([{
    "#": i, "Line": t.line, "Col": t.col, "Lexeme": t.lexeme.replace("\n", "\\n").replace("\t", "\\t"),
    "Token": t.type,
    "Other matches (length)": ", ".join(f"{k} ({v})" for k, v in t.candidates.items() if k != t.type),
} for i, t in enumerate(visible, 1)])
st.dataframe(table, hide_index=True, height=360)
st.download_button("Download tokens as CSV", table.to_csv(index=False), "tokens.csv", "text/csv")

counts = pd.Series([t.type for t in tokens if not t.skip]).value_counts()
if not counts.empty:
    st.subheader("Token counts")
    st.bar_chart(counts)

# ------------------------------------------------- 3. how a decision is made
st.divider()
st.header("3 · How the lexer decides (maximal munch)")
st.markdown("At each position, every token's DFA reads as far as it can and remembers the "
            "**last accepting position**. The **longest** match wins; on a tie, the token "
            "with **higher priority** wins.")
non_skip = [t for t in tokens if not t.skip]
if non_skip:
    labels = [f"{i}: {t.lexeme!r} → {t.type}" for i, t in enumerate(non_skip, 1)]
    default = next((i for i, t in enumerate(non_skip) if len(t.candidates) > 1), 0)
    chosen = non_skip[labels.index(st.selectbox("Pick a token", labels, index=default))]
    order = {s.name: i for i, s in enumerate(specs, 1)}
    st.dataframe(pd.DataFrame([{
        "Token type": k, "Priority": order[k], "Longest match": v,
        "Matched text": chosen.lexeme[:v],
        "Result": "✅ chosen" if k == chosen.type else ("shorter" if v < len(chosen.lexeme) else "same length, lower priority"),
    } for k, v in sorted(chosen.candidates.items(), key=lambda kv: order[kv[0]])]),
        hide_index=True)
    st.caption("Try typing `iffy`, `if`, `==`, `<=`, `12.5` or `12.` in the source code above to see the rules in action.")
