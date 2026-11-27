import os
import pandas as pd
from typing import TypedDict, Optional
from dotenv import load_dotenv
from google import genai
from langgraph.graph import StateGraph, END

load_dotenv()
client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
MODEL = "gemini-3.5-flash-lite"
MAX_TRIES = 3

df = pd.read_csv("sales.csv")
schema = f"""
Columns and types:
{df.dtypes.to_string()}

First 3 rows:
{df.head(3).to_string()}
"""


# 1. STATE: the notebook that every node reads from and writes to
class AgentState(TypedDict):
    question: str
    code: str
    result: Optional[str]
    error: Optional[str]
    attempts: int


# 2. NODES: each one is a function that takes state and returns updates
def generate_code(state: AgentState):
    prompt = f"""You are a data analyst. A pandas DataFrame named `df` is already loaded.

{schema}

Write Python pandas code that answers this question: {state['question']}
Store the final answer in a variable called `result`.
If the data does not contain the information needed, set result to a short string starting with "CANNOT ANSWER:" that explains why.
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
    print(f"\n--- Attempt {state['attempts'] + 1} ---\n{code}")
    return {"code": code, "attempts": state["attempts"] + 1}


def run_code(state: AgentState):
    scope = {"df": df.copy(), "pd": pd}
    try:
        exec(state["code"], scope)
        return {"result": str(scope["result"]), "error": None}
    except Exception as e:
        err = f"{type(e).__name__}: {e}"
        print("Error:", err)
        return {"result": None, "error": err}

def explain(state: AgentState):
    if state["error"]:
        return {"result": f"Sorry, I could not answer that. Last error: {state['error']}"}
    prompt = f"""Question: {state['question']}
Raw result: {state['result']}

Write a clear 1-2 sentence answer for a non-technical user. Use only the raw result, do not invent numbers."""
    response = client.models.generate_content(model=MODEL, contents=prompt)
    return {"result": response.text.strip()}


# 3. CONDITIONAL EDGE: decides where to go next
def should_retry(state: AgentState):
    if state["error"] is None:
        return "done"
    if state["attempts"] >= MAX_TRIES:
        return "done"
    return "retry"


# 4. BUILD THE GRAPH
graph = StateGraph(AgentState)
graph.add_node("generate_code", generate_code)
graph.add_node("run_code", run_code)
graph.add_node("explain", explain)

graph.set_entry_point("generate_code")
graph.add_edge("generate_code", "run_code")
graph.add_conditional_edges(
    "run_code",
    should_retry,
    {"retry": "generate_code", "done": "explain"},
)
graph.add_edge("explain", END)

app = graph.compile()

# 5. RUN IT
final = app.invoke({
    "question": "What is the percentage increase in the total  revenue of phone?",
    "code": "",
    "result": None,
    "error": None,
    "attempts": 0,
})

print("\nANSWER:", final["result"])