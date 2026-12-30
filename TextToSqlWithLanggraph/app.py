import re
import sqlite3
from langchain_ollama import ChatOllama
import pandas as pd
import streamlit as st
from langchain_community.utilities import SQLDatabase
from langchain_core.prompts import ChatPromptTemplate
from agent_graph import DB_FILE, build_graph
import uuid

st.set_page_config(page_title="Local Text-to-SQL Engine", page_icon="🗄️", layout="wide")
st.title("🗄️ Local Text-to-SQL Engine (Ollama + SQLite)")

# --- 2. Connect SQLite & Qwen 3.5 ---
DB_FILE = "enterprise_sales.db"
db = SQLDatabase.from_uri(f"sqlite:///{DB_FILE}")
llm = ChatOllama(model="qwen3.5:4b", temperature=0)

with st.sidebar:
    st.header("Configuration")
    db_path = st.text_input("SQLite DB Path", value="enterprise_sales.db")
    model_name = st.text_input("Ollama Model", value="qwen3.5:4b")
    temperature = st.slider("Temperature", 0.0, 0.5, 0.0, 0.05)

    st.header("Database Context")
    st.write(f"**Connected:** `{DB_FILE}`")
   # st.write(f"**Session Thread:** `{st.session_state.thread_id[:8]}...`")
    st.write("**Tables:**", db.get_usable_table_names())
    with st.expander("View Raw Schema"):
        st.code(db.get_table_info(), language="sql")


# --- 3. Natural Language to SQL Generation ---
prompt = ChatPromptTemplate.from_messages([
    (
        "system",
        "You are an expert SQLite data engineer. Given the schema below, write a valid, "
        "read-only SELECT query to answer the user's question. Return ONLY the raw SQL query. "
        "Do NOT include markdown backticks (```sql), explanations, or comments.\n\n"
        "Schema:\n{schema}",
    ),
    ("human", "{question}"),
])

question = st.text_input(
    "Ask a business question about your data:",
    placeholder="e.g., Show total revenue by region for Enterprise customers",
)

if "generated_sql" not in st.session_state:
    st.session_state.generated_sql = ""
if "graph" not in st.session_state:
    st.session_state.graph = build_graph()
if "thread_id" not in st.session_state:
    st.session_state.thread_id = str(uuid.uuid4())

config = {"configurable": {"thread_id": st.session_state.thread_id}}

def clean_sql(raw_output: str) -> str:
    # Strip markdown fences or thinking tags if Qwen outputs them
    text = raw_output.strip()
    if "</think>" in text:
        text = text.split("</think>")[-1].strip()
    return text.replace("```sql", "").replace("```", "").strip()


if (st.button("Generate SQL", type="primary") and question):
        
        # Start a fresh thread per question
        st.session_state.thread_id = str(uuid.uuid4())
        config = {"configurable": {"thread_id": st.session_state.thread_id}}

        initial_state = {
            "question": question,
            "schema": db.get_table_info(),
            "attempts": 0,
            "error": "",
        }

        st.write("Generating SQL query...")

        with st.spinner("Agent generating & validating SQL..."):
            st.session_state.graph.invoke(initial_state, config)
        # with st.spinner("Qwen 3.5 is analyzing schema and writing SQL..."):

        #     schema=db.get_table_info()
        #     chain = prompt | llm
        #     response = chain.invoke({"schema": schema, "question": question})
        #     st.subheader("Generated SQL Query:")
        #     st.code(response.content, language="sql")
        #     st.session_state.generated_sql = clean_sql(response.content)
        #     st.session_state.schema=schema
        #     st.session_state.question=question

# --- 4. Human-in-the-Loop (HITL) Review & Safe Execution ---
if st.session_state.generated_sql:
    st.subheader("Review Generated SQL (Human-in-the-Loop)")
    approved_sql = st.text_area(
    "Inspect or edit the SQL query before running against SQLite:",
    value=st.session_state.generated_sql,
    height=120,)

if st.button("Approve & Execute Query"):
    # Basic safety guardrail: block destructive statements
    forbidden = ("DROP ", "DELETE ", "UPDATE ", "INSERT ", "ALTER ", "TRUNCATE ")
    if any(approved_sql.upper().lstrip().startswith(cmd) for cmd in forbidden):
        st.error("Blocked: Only read-only SELECT queries are permitted.")
    else:
        try:
            # Execute the SQL query and display results
            with sqlite3.connect(DB_FILE) as conn:
                df = pd.read_sql_query(approved_sql, conn)
                #conn.close()
                st.subheader("Query Results:")
                st.dataframe(df, use_container_width=True)
        except Exception as e:
            st.error(f"Error executing SQL query: {e}")

                    
