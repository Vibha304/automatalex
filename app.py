"""RegexForge — DFA to Regular Expression converter (Streamlit UI).

Run with:   streamlit run app.py
"""
import json
import re

import pandas as pd
import streamlit as st

from dfa import DFA
from examples import EXAMPLES
from state_elimination import dfa_to_regex, gnfa_to_dot, steps_to_markdown
from verify import verify

st.set_page_config(page_title="RegexForge", page_icon="🔁", layout="wide")
st.title("RegexForge: DFA → Regular Expression")
st.caption("Converts a DFA to an equivalent regular expression with the State Elimination method, "
           "shows every step, and verifies the result by testing thousands of strings.")


def parse_list(text: str) -> list[str]:
    return [t.strip() for t in text.split(",") if t.strip()]


# ------------------------------------------------------------------ 1. input
with st.sidebar:
    st.header("1 · Define the DFA")
    source = st.radio("Start from", ["Example", "Blank DFA", "Upload JSON"], horizontal=True)

    if source == "Example":
        name = st.selectbox("Example", list(EXAMPLES))
        base, tag = EXAMPLES[name], f"ex-{name}"
    elif source == "Upload JSON":
        up = st.file_uploader("DFA file (.json)", type="json")
        if up is None:
            st.info("Upload a DFA in the JSON format shown in the README.")
            st.stop()
        try:
            base, tag = DFA.from_dict(json.load(up)), f"up-{up.name}-{up.size}"
        except Exception as exc:  # bad file
            st.error(f"Could not read that file: {exc}")
            st.stop()
    else:
        base, tag = DFA(["q0", "q1"], ["0", "1"], "q0", set(), {}), "blank"

    states = parse_list(st.text_input("States (comma-separated)", ", ".join(base.states),
                                      key=f"states-{tag}"))
    alphabet = parse_list(st.text_input("Alphabet (single characters, comma-separated)",
                                        ", ".join(base.alphabet), key=f"alpha-{tag}"))
    if not states or not alphabet:
        st.warning("Enter at least one state and one symbol.")
        st.stop()
    start = st.selectbox("Start state", states,
                         index=states.index(base.start) if base.start in states else 0,
                         key=f"start-{tag}-{'|'.join(states)}")
    finals = st.multiselect("Final states", states,
                            default=[s for s in states if s in base.finals],
                            key=f"finals-{tag}-{'|'.join(states)}")

st.subheader("Transition table")
st.caption("Pick the next state for each (state, symbol). Leave a cell empty for "
           "no transition (the string is rejected there).")
table = pd.DataFrame([[base.delta.get((s, a), "") for a in alphabet] for s in states],
                     index=states, columns=alphabet)
edited = st.data_editor(
    table,
    column_config={a: st.column_config.SelectboxColumn(a, options=[""] + states) for a in alphabet},
    key=f"table-{tag}-{'|'.join(states)}-{'|'.join(alphabet)}",
)

delta = {}
for s in states:
    for a in alphabet:
        q = edited.at[s, a]
        if isinstance(q, str) and q.strip():
            delta[(s, a)] = q.strip()
dfa = DFA(states, alphabet, start, set(finals), delta)

errors = dfa.validate()
if errors:
    for e in errors:
        st.error(e)
    st.stop()
if not finals:
    st.warning("No final states selected, so the DFA accepts nothing (L = ∅).")

col_graph, col_info = st.columns([3, 2])
with col_graph:
    st.subheader("State diagram")
    st.graphviz_chart(dfa.to_dot())
with col_info:
    st.subheader("Summary")
    st.markdown(f"- **States:** {len(states)}  \n- **Alphabet:** {{{', '.join(alphabet)}}}  \n"
                f"- **Start:** {start}  \n- **Final:** {', '.join(finals) or '—'}  \n"
                f"- **Complete DFA:** {'yes' if dfa.is_complete() else 'no (missing moves go to a dead state)'}")
    st.download_button("Download DFA as JSON", json.dumps(dfa.to_dict(), indent=2),
                       file_name="dfa.json", mime="application/json")

# ------------------------------------------------------------- 2. convert
st.divider()
st.header("2 · Convert with State Elimination")
useful = [s for s in states if s in dfa.useful_states()]
c1, c2 = st.columns([3, 1])
with c1:
    order = st.multiselect("Elimination order (pick in the order you want; the rest follow in table order)",
                           useful, default=useful, key=f"order-{tag}-{'|'.join(useful)}")
with c2:
    prune = st.checkbox("Remove useless states first", value=True,
                        help="Unreachable states and dead states never affect the language.")

res = dfa_to_regex(dfa, order, prune)

st.success("Regular expression")
st.code(res.regex.to_str(), language=None)
st.caption(f"Length: {len(res.regex.to_str())} characters · Python `re` pattern: `{res.regex.to_python()}`")

st.subheader("Step-by-step")
st.caption("Red edges were created or changed in that step.")
for i, step in enumerate(res.steps):
    with st.expander(f"Step {i}: {step.title}", expanded=(i == 0 or i == len(res.steps) - 1)):
        g, txt = st.columns([3, 2])
        with g:
            st.graphviz_chart(gnfa_to_dot(step, res.start_name, res.final_name))
        with txt:
            for line in step.lines:
                st.markdown(f"- `{line}`" if "⇒" in line else f"- {line}")

st.download_button("Download steps (Markdown, for the report)", steps_to_markdown(dfa, res),
                   file_name="conversion_steps.md", mime="text/markdown")

# ------------------------------------------------------------- 3. verify
st.divider()
st.header("3 · Verify DFA ≡ Regex")
v1, v2 = st.columns(2)
with v1:
    max_len = st.slider("Test every string up to length", 1, 14, 10)
with v2:
    samples = st.slider("Extra random longer strings", 0, 2000, 300, step=100)

rep = verify(dfa, res.regex, max_len=max_len, random_samples=samples)
m1, m2, m3 = st.columns(3)
m1.metric("Strings tested", f"{rep.tested:,}")
m2.metric("Accepted by DFA", f"{rep.accepted:,}")
m3.metric("Mismatches", len(rep.mismatches))
if rep.exhaustive_up_to < max_len:
    st.caption(f"Exhaustive test capped at length {rep.exhaustive_up_to} to keep it fast "
               f"(alphabet size {len(alphabet)}).")
if rep.ok:
    st.success("The DFA and the regular expression agree on every tested string.")
else:
    st.error("Mismatch found: the conversion has a bug.")
    st.dataframe(pd.DataFrame(rep.mismatches[:50], columns=["string", "DFA", "regex"]))

st.subheader("Try a string")
word = st.text_input("Input string", "")
if word and any(ch not in alphabet for ch in word):
    st.warning("The string contains symbols outside the alphabet, so the DFA rejects it.")
d_ok = dfa.accepts(word)
r_ok = re.fullmatch(res.regex.to_python(), word) is not None
t1, t2 = st.columns(2)
t1.markdown(f"**DFA:** {'✅ accepted' if d_ok else '❌ rejected'}  \n"
            f"Path: {' → '.join(dfa.trace(word))}")
t2.markdown(f"**Regex:** {'✅ matches' if r_ok else '❌ no match'}")
