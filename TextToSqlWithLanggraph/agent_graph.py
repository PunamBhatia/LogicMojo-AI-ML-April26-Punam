# 3-node state machine (generate_sql → validate_guardrails → execute_sql
import sqlite3
from typing import TypedDict
import pandas as pd
from langchain_community.utilities import SQLDatabase
from langchain_core.prompts import ChatPromptTemplate
from langchain_ollama import ChatOllama
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph

DB_FILE = "enterprise_sales.db"
db = SQLDatabase.from_uri(f"sqlite:///{DB_FILE}")
llm = ChatOllama(model="qwen3.5:4b", temperature=0)


#define agent state class
class AgentState(TypedDict):
    question: str
    schema: str
    generated_sql: str
    error_message: str
    attempts: int
    is_safe: bool
    validated_sql: str
    results_json: str


def clean_sql(raw_output: str) -> str:
    text = raw_output.strip()
    if "</think>" in text:
        text = text.split("</think>")[-1].strip()
    return text.replace("```sql", "").replace("```", "").strip()

# 2. Node 1: Generate or Self-Correct SQL
def generate_sql_node(state: AgentState) -> dict:
    attempts = state.get("attempts", 0) + 1
    error_context = ""
    #schema =db.get_table_info()
    if state.get("error_message"):
        error_context = (
            f"\nYour previous SQL failed with error: {state['error_message']}\n"
            f"Previous SQL: {state['generated_sql']}\n"
            "Fix the syntax or column/table names based on the schema."
        )

    prompt = ChatPromptTemplate.from_messages([
        (
            "system",
            "You are an enterprise SQLite data engineer. Write a valid, read-only SELECT "
            "query for the schema below. Return ONLY raw SQL—no markdown or explanations.\n\n"
            "Schema:\n{schema}{error_context}",
        ),
        ("human", "{question}"),
    ])

    chain = prompt | llm
    response = chain.invoke({
        "schema": state["schema"],
        "error_context": error_context,
        "question": state["question"],
    })
    #state["generated_sql"] = clean_sql(response.content)
    #schema=state["schema"]
    #question=state["question"]  
    return {"generated_sql": clean_sql(response.content), "attempts": attempts, "error_message": ""}


# 3. Node 2: Deterministic Security Guardrail
def validate_guardrails_node(state: AgentState) -> dict:
    sql = state["generated_sql"].upper().lstrip()
    forbidden = ("DROP ", "DELETE ", "UPDATE ", "INSERT ", "ALTER ", "TRUNCATE ", "PRAGMA ")
    if not sql.startswith("SELECT") or any(cmd in sql for cmd in forbidden):
        return {
            "is_safe": False,
            "error_message": "Security Policy Violation: Only read-only SELECT queries are permitted.",
        }
    return {"is_safe": True, "error_message": ""}

# 4. Node 3: Execute Query Against SQLite
def execute_sql_node(state: AgentState) -> dict:
    try:
        conn = sqlite3.connect(DB_FILE)
        df = pd.read_sql_query(state["generated_sql"], conn)
        conn.close()
        return {"results_json": df.to_json(orient="records"), "error_message": ""}
    except Exception as e:
        return {"error": str(e)}

# 5. Conditional Routing Logic
## Routing function returns simple labels, not node names
def route_after_validation(state: AgentState) -> str:
    if not state["is_safe"]:
        return END
    return "execute_sql"

# Routing function returns simple labels, not node names
def route_after_execution(state: AgentState) -> str:
    if state.get("error_message") and state.get("attempts", 0) < 3:
        return "generate_sql"  # Self-correction loop
    return END

# 6. Compile StateGraph with Memory Checkpointer & HITL Interrupt
#This implements a 3-node state machine (generate_sql → validate_guardrails → execute_sql)
def build_graph():
    workflow = StateGraph(AgentState)
    workflow.add_node("generate_sql", generate_sql_node)
    workflow.add_node("validate_guardrails", validate_guardrails_node)
    workflow.add_node("execute_sql", execute_sql_node)
    
    workflow.add_edge(START, "generate_sql")
    workflow.add_edge("generate_sql", "validate_guardrails")
    #workflow.add_edge("validate_guardrails", "execute_sql", condition=route_after_validation)
    workflow.add_conditional_edges(
        "validate_guardrails",
        route_after_validation,
        {"execute_sql": "execute_sql", END: END},#{label: node_name}
    )
    workflow.add_conditional_edges(
        "execute_sql",
        route_after_execution,
        {"generate_sql": "generate_sql", END: END},
    )
    #workflow.add_edge("generate_sql", END)
   
    # 4. Compile into a runnable app
    memory = MemorySaver()
    # Pause execution right before running SQL so a human can inspect/edit
    return workflow.compile(checkpointer=memory, interrupt_before=["execute_sql"])