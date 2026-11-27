import os
import pandas as pd
from dotenv import load_dotenv
from google import genai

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

question = "Which month had the highest total revenue?"


def ask_ai(prompt):
    response = client.models.generate_content(model=MODEL, contents=prompt)
    code = response.text
    return code.replace("```python", "").replace("```", "").strip()


def run_code(code):
    """Runs the code. Returns (result, error). One of them is None."""
    scope = {"df": df.copy(), "pd": pd}
    try:
        exec(code, scope)
        return scope["result"], None
    except Exception as e:
        return None, f"{type(e).__name__}: {e}"


base_prompt = f"""You are a data analyst. A pandas DataFrame named `df` is already loaded.

{schema}

Write Python pandas code that answers this question: {question}
Store the final answer in a variable called `result`.
Return ONLY the code, no explanation, no markdown fences."""

prompt = base_prompt

for attempt in range(1, MAX_TRIES + 1):
    print(f"\n--- Attempt {attempt} ---")
    code = ask_ai(prompt)
    if attempt == 1:  # TEMPORARY: force a failure on the first try
        code = "result = df['sale_date'].max()"
    print("Code:\n", code)

    result, error = run_code(code)

    if error is None:
        print("\nANSWER:\n", result)
        break

    print("Error:", error)
    # Build a new prompt that includes the failed code and the error
    prompt = f"""{base_prompt}

Your previous code was:
{code}

It failed with this error:
{error}

Fix the code. Return ONLY the corrected code."""
else:
    print("\nSorry, could not answer after", MAX_TRIES, "tries.")