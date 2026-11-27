import os, time
from dotenv import load_dotenv
from google import genai

load_dotenv()
client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])

MODELS = ["gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-3.6-flash"]

for model in MODELS:
    try:
        print(f"Trying {model}...")
        start = time.time()
        response = client.models.generate_content(
            model=model,
            contents="Say hello in one short sentence.",
        )
        print("Reply:", response.text)
        print(f"Worked with {model} in {time.time() - start:.1f} seconds")
        break
    except Exception as e:
        print(f"{model} failed: {str(e)[:150]}")