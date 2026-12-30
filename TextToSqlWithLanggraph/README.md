# Enterprise Text-to-SQL & Analytics Agent

A local-first, governance-aware Text-to-SQL agent built with **LangGraph**, **Ollama (Qwen 3.5)**, **SQLite**, and **Streamlit**. Designed for enterprise data workflows requiring strict read-only guardrails, human-in-the-loop (HITL) approval gates, and automated SQL self-correction.

## Architecture & State Routing

```mermaid
flowchart TD
    Start([User Question + Schema]) --> Gen[Node: generate_sql<br/>Qwen 3.5 Local Inference]
    Gen --> Guard[Node: validate_guardrails<br/>Deterministic AST/Keyword Check]
    Guard -->|Unsafe / DDL/DML| Block([End: Blocked by Policy])
    Guard -->|Safe SELECT| HITL{{Interrupt Gate:<br/>Human-in-the-Loop Review}}
    HITL -->|Approved / Edited| Exec[Node: execute_sql<br/>SQLite Read Execution]
    Exec -->|Syntax/Schema Error<br/>Attempts < 3| Gen
    Exec -->|Success| Output([Render DataFrame & Chart])
```

## Key Enterprise Patterns
* **Stateful Execution (`LangGraph`):** Uses `MemorySaver` checkpointing and `interrupt_before` to pause graph execution for human auditing without losing execution context.
* **Deterministic Security Guardrails:** Enforces read-only `SELECT` execution prior to database connection, preventing prompt-injection `DROP`/`DELETE`/`UPDATE` mutations.
* **Self-Correction Loop:** Captures SQLite execution exceptions and feeds error tracebacks back into the LLM state (up to 3 bounded retries) for autonomous query repair.
* **Zero-Data-Leakage Inference:** Runs 100% locally via Ollama (`qwen3.5:4b`), keeping proprietary database schemas and query results off external APIs.

## Quickstart
1. **Pull Local Model:** `ollama pull qwen3.5:4b`
2. **Create Environment:** `python -m venv .venv && .venv\Scripts\activate`
3. **Install Dependencies:** `pip install -r requirements.txt`
4. **Run Application:** `streamlit run text2sql.py`