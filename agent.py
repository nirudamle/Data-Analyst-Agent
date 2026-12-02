import os
import pandas as pd
from typing import TypedDict, Optional, Any
from dotenv import load_dotenv
from google import genai
from langgraph.graph import StateGraph, END
from sandbox import run_in_sandbox

load_dotenv()
client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
MODEL = "gemini-3.5-flash-lite"
MAX_TRIES = 3

import time

def call_llm(prompt, tries=5):
    for i in range(tries):
        try:
            return client.models.generate_content(model=MODEL, contents=prompt).text
        except Exception:
            if i == tries - 1:
                raise
            time.sleep(4 * (i + 1))  # wait 4s, 8s, 12s...


class AgentState(TypedDict):
    question: str
    df: Any
    code: str
    result: Optional[str]
    error: Optional[str]
    attempts: int
    answer: Optional[str]
    context: str


def make_schema(df):
    return f"""
Columns and types:
{df.dtypes.to_string()}

First 3 rows:
{df.head(3).to_string()}
"""


def generate_code(state: AgentState):
    prompt = f"""You are a data analyst. A pandas DataFrame named `df` is already loaded.

{make_schema(state['df'])}

Write Python pandas code that answers this question: {state['question']}
Store the final answer in a variable called `result`.
If the data does not contain the information needed, set result to a short string starting with "CANNOT ANSWER:" that explains why.
If the question is ambiguous, pick the most reasonable interpretation and include it in the result, for example: "66.67% (increase from 2024-01 to 2024-03)".
Return ONLY the code, no explanation, no markdown fences."""

    if state.get("context"):
        prompt += f"""

Business definitions relevant to this question (use them exactly):
{state['context']}"""

    if state.get("error"):
        prompt += f"""

Your previous code was:
{state['code']}

It failed with this error:
{state['error']}

Fix the code. Return ONLY the corrected code."""

    code = call_llm(prompt).replace("```python", "").replace("```", "").strip()
    return {"code": code, "attempts": state["attempts"] + 1}


def run_code(state: AgentState):
    result, error = run_in_sandbox(state["code"], state["df"])
    return {"result": result, "error": error}


def should_retry(state: AgentState):
    if state["error"] is None or state["attempts"] >= MAX_TRIES:
        return "done"
    return "retry"


def explain(state: AgentState):
    if state["error"]:
        return {"answer": f"Sorry, I could not answer that. Last error: {state['error']}"}
    prompt = f"""Question: {state['question']}
Raw result: {state['result']}

Write a clear 1-2 sentence answer for a non-technical user. Use only the raw result, do not invent numbers, and mention any time period or assumption included in it."""
    return {"answer": call_llm(prompt).strip()}


graph = StateGraph(AgentState)
graph.add_node("generate_code", generate_code)
graph.add_node("run_code", run_code)
graph.add_node("explain", explain)
graph.set_entry_point("generate_code")
graph.add_edge("generate_code", "run_code")
graph.add_conditional_edges(
    "run_code", should_retry, {"retry": "generate_code", "done": "explain"}
)
graph.add_edge("explain", END)
app_graph = graph.compile()


from rag import retrieve

def answer_question(df, question, index=None):
    context = "\n".join(retrieve(index, question)) if index is not None else ""
    final = app_graph.invoke({
        "question": question, "df": df, "code": "", "context": context,
        "result": None, "error": None, "attempts": 0, "answer": None,
    })
    return {
        "answer": final["answer"],
        "raw_result": final["result"],
        "code": final["code"],
        "attempts": final["attempts"],
        "error": final["error"],
    }

def stream_question(df, question, index=None):
    """Yields events as the graph runs, instead of waiting for the end."""
    yield {"type": "status", "text": "Retrieving data definitions..." if index is not None else "Reading the dataset..."}
    context = "\n".join(retrieve(index, question)) if index is not None else ""
    init = {
        "question": question, "df": df, "code": "", "context": context,
        "result": None, "error": None, "attempts": 0, "answer": None,
    }
    final = dict(init)
    yield {"type": "status", "text": "Writing pandas code..."}

    for update in app_graph.stream(init, stream_mode="updates"):
        for node, upd in update.items():
            final.update(upd)
            if node == "generate_code":
                yield {"type": "code", "code": upd["code"], "attempt": upd["attempts"]}
                yield {"type": "status", "text": "Running in sandbox..."}
            elif node == "run_code":
                if upd["error"] and final["attempts"] < MAX_TRIES:
                    yield {"type": "retry", "error": upd["error"]}
                    yield {"type": "status", "text": "Fixing the code..."}
                else:
                    yield {"type": "status", "text": "Writing the answer..."}

    yield {
        "type": "final",
        "answer": final["answer"],
        "raw_result": final["result"],
        "code": final["code"],
        "attempts": final["attempts"],
        "error": final["error"],
    }