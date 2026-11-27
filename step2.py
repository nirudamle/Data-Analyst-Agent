import os
import pandas as pd
from dotenv import load_dotenv
from google import genai

load_dotenv()
client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
MODEL = "gemini-3.5-flash-lite"

# 1. Load data and describe it
df = pd.read_csv("sales.csv")
schema = f"""
Columns and types:
{df.dtypes.to_string()}

First 3 rows:
{df.head(3).to_string()}
"""

# 2. Ask the AI for code
question = "What is the average customer age?"
print("QUESTION:", question)

prompt = f"""You are a data analyst. A pandas DataFrame named `df` is already loaded.

{schema}

Write Python pandas code that answers this question: {question}
Store the final answer in a variable called `result`.
If the data does not contain the information needed, set result to a short string starting with "CANNOT ANSWER:" that explains which column is missing.
Return ONLY the code, no explanation, no markdown fences."""

response = client.models.generate_content(model=MODEL, contents=prompt)
code = response.text

# 3. Clean the code (AI sometimes adds ```python fences anyway)
code = code.replace("```python", "").replace("```", "").strip()

print("AI wrote this code:\n")
print(code)

# 4. Run the code
print("\nRunning it...\n")
scope = {"df": df, "pd": pd}   # the variables the code is allowed to see
exec(code, scope)              # exec = "run this text as Python code"

# 5. Read the answer
print("ANSWER:", scope["result"])