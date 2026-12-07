"""AutomataLex: entry point.

Run with:   streamlit run app.py

Page 1 (converter_page.py): DFA -> Regular Expression by State Elimination.
Page 2 (lexer_page.py):     Application: a lexical analyser built from
                            DFA-derived regular expressions.
"""
import streamlit as st

st.set_page_config(page_title="AutomataLex", page_icon="🔁", layout="wide")

pages = st.navigation([
    st.Page("converter_page.py", title="DFA → Regex Converter", icon="🔁", default=True),
    st.Page("lexer_page.py", title="Application: Lexer", icon="🧩"),
])
pages.run()
