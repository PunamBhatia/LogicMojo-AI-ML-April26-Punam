import uuid
import json
import streamlit as st
import pandas as pd
from langchain_ollama import ChatOllama
from langchain_community.utilities import SQLDatabase
from agent_graph import DB_FILE, build_graph #user defined module for graph-based agent

st.set_page_config(page_title="Enterprise Text-to-SQL", layout="wide")
st.title("Enterprise Text-to-SQL & Analytics Agent")
st.caption("Powered by LangGraph State Machine • Local Qwen 3.5 • Human-in-the-Loop Governance")

db = SQLDatabase.from_uri(f"sqlite:///{DB_FILE}")
if "generated_sql" not in st.session_state:
    st.session_state.generated_sql = ""
if "graph" not in st.session_state:
    st.session_state.graph = build_graph()
if "thread_id" not in st.session_state:
    st.session_state.thread_id = str(uuid.uuid4())

config = {"configurable": {"thread_id": st.session_state.thread_id}}

with st.sidebar:
    st.header("System Telemetry")
    st.write(f"**Database:** `{DB_FILE}`")
    st.write(f"**Session Thread:** `{st.session_state.thread_id[:8]}...`")
    with st.expander("Database Schema"):
        st.code(db.get_table_info(), language="sql")

question = st.text_input(
    "Ask an analytical question:",
    placeholder="e.g., Total revenue by region for Enterprise customers",
)


if st.button("Run Agent", type="primary") and question:
    # Start a fresh thread per question
    st.session_state.thread_id = str(uuid.uuid4())
    config = {"configurable": {"thread_id": st.session_state.thread_id}}

    initial_state = {
        "question": question,
        "schema": db.get_table_info(),
        "attempts": 0,
        "error_message": "",
    }
    with st.spinner("Agent generating & validating SQL..."):
        st.session_state.graph.invoke(initial_state, config)

    # if st.session_state.generated_sql:
    #     st.subheader("Review Generated SQL (Human-in-the-Loop)")
    #     approved_sql = st.text_area(
    #     "Inspect or edit the SQL query before running against SQLite:",
    #     value=st.session_state.generated_sql,
    #     height=120,)

# Inspect current graph state
snapshot = st.session_state.graph.get_state(config)
if snapshot.values:
    state = snapshot.values
    if not state.get("is_safe", True):
        st.error(state.get("error_message"))
    elif "execute_sql" in snapshot.next:
        st.success("SQL validated successfully. Executing query...")
        st.warning("Graph Paused at Governance Gate: Human Approval Required")
        edited_sql = st.text_area("Review or modify SQL:", value=state["generated_sql"], height=120)
        if st.button("Approve & Resume Graph"):
            # Update graph state with any human edits before resuming
            st.session_state.graph.update_state(config, {"generated_sql": edited_sql})
            with st.spinner("Executing query (with auto-retry on syntax errors)..."):
                st.session_state.graph.invoke(None, config)
            st.rerun()

    # Display Final Output once graph reaches END
    final_state = st.session_state.graph.get_state(config).values
    if final_state.get("results_json"):
        st.success(f"Query executed cleanly (Attempts: {final_state.get('attempts')})")
        #df = pd.read_json(final_state["results_json"])
        data = json.loads(final_state["results_json"])
        df = pd.DataFrame(data)
        st.dataframe(df, use_container_width=True)

    elif final_state.get("error_message") and snapshot.next == ():
        st.error(f"Failed after {final_state.get('attempts')} attempts: {final_state['error_message']}")