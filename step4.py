import os
import pandas as pd
from typing import TypedDict, Optional, Any
from dotenv import load_dotenv
from google import genai
from langgraph.graph import StateGraph, END

load_dotenv()
client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
MODEL = "gemini-3.5-flash-lite"
MAX_TRIES = 3


class AgentState(TypedDict):
    question: str
    df: Any
    code: str
    result: Optional[str]
    error: Optional[str]
    attempts: int
    answer: Optional[str]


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

    if state.get("error"):
        prompt += f"""

Your previous code was:
{state['code']}

It failed with this error:
{state['error']}

Fix the code. Return ONLY the corrected code."""

    response = client.models.generate_content(model=MODEL, contents=prompt)
    code = response.text.replace("```python", "").replace("```", "").strip()
    return {"code": code, "attempts": state["attempts"] + 1}


def run_code(state: AgentState):
    scope = {"df": state["df"].copy(), "pd": pd}
    try:
        exec(state["code"], scope)
        return {"result": str(scope["result"]), "error": None}
    except Exception as e:
        return {"result": None, "error": f"{type(e).__name__}: {e}"}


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
    response = client.models.generate_content(model=MODEL, contents=prompt)
    return {"answer": response.text.strip()}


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


def answer_question(df, question):
    """The one function the API will call."""
    final = app_graph.invoke({
        "question": question, "df": df, "code": "",
        "result": None, "error": None, "attempts": 0, "answer": None,
    })
    return {
        "answer": final["answer"],
        "raw_result": final["result"],
        "code": final["code"],
        "attempts": final["attempts"],
        "error": final["error"],
    }