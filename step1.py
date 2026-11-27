import os
import pandas as pd
from dotenv import load_dotenv
from google import genai

load_dotenv()  # reads your API key from the .env file
client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])

# 1. Load the data
df = pd.read_csv("sales.csv")

# 2. Describe the data to the AI (this is called the "schema")
schema = f"""
Columns and types:
{df.dtypes.to_string()}

First 3 rows:
{df.head(3).to_string()}
"""

# 3. The question
question = "Which product made the most total revenue?"

# 4. The instructions we send to the AI
prompt = f"""You are a data analyst. A pandas DataFrame named `df` is already loaded.

{schema}

Write Python pandas code that answers this question: {question}
Store the final answer in a variable called `result`.
Return ONLY the code, no explanation, no markdown fences."""

# 5. Ask the AI
response = client.models.generate_content(
    model="gemini-3.5-flash-lite",
    contents=prompt,
)

print("AI wrote this code:\n")
print(response.text)