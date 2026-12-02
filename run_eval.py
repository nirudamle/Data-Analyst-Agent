import re, time, json
import numpy as np
import pandas as pd
from agent import answer_question

# ---- 1. Build a test dataset with a fixed seed (same data every run) ----
rng = np.random.default_rng(42)
n = 300
price_map = {"Laptop": 55000, "Phone": 20000, "Tablet": 25000, "Monitor": 12000}
df = pd.DataFrame({
    "date": (pd.to_datetime("2024-01-01") + pd.to_timedelta(rng.integers(0, 365, n), unit="D")).strftime("%Y-%m-%d"),
    "product": rng.choice(list(price_map), n),
    "region": rng.choice(["North", "South", "East", "West"], n),
    "units": rng.integers(1, 20, n),
})
df["price"] = df["product"].map(price_map)
df["revenue"] = df["units"] * df["price"]
df.drop(columns="revenue").to_csv("eval_data.csv", index=False)
data = pd.read_csv("eval_data.csv")  # what the agent sees (no revenue column)

# ---- 2. Questions with ground truth computed by pandas ----
rev = data["units"] * data["price"]
cases = [
    ("What is the total revenue?", float(rev.sum())),
    ("Which product made the most total revenue?", rev.groupby(data["product"]).sum().idxmax()),
    ("Which region sold the most units?", data.groupby("region")["units"].sum().idxmax()),
    ("What is the average units per sale?", round(float(data["units"].mean()), 2)),
    ("How many sales had more than 10 units?", int((data["units"] > 10).sum())),
    ("What is the total units sold in the North region?", int(data.loc[data["region"] == "North", "units"].sum())),
    ("What is the average revenue per sale in the West region?", round(float(rev[data["region"] == "West"].mean()), 2)),
    ("How many distinct products are there?", int(data["product"].nunique())),
    ("What is the average customer age?", "CANNOT ANSWER"),  # should refuse, not invent
]


def is_correct(expected, raw):
    if raw is None:
        return False
    if isinstance(expected, str):
        return expected.lower() in raw.lower()
    nums = [float(x.replace(",", "")) for x in re.findall(r"-?\d[\d,]*\.?\d*", raw) if any(c.isdigit() for c in x)]
    return any(abs(v - expected) <= max(0.01, abs(expected) * 0.005) for v in nums)


# ---- 3. Run the agent on every case ----
results = []
for question, expected in cases:
    start = time.time()
    try:
        out = answer_question(data, question)
        ok = is_correct(expected, out["raw_result"])
        attempts = out["attempts"]
        raw = out["raw_result"]
    except Exception as e:
        ok, attempts, raw = False, 0, f"CRASH: {e}"
    secs = time.time() - start
    print(f"{'PASS' if ok else 'FAIL'} | {attempts} tries | {secs:.1f}s | {question}")
    if not ok:
        print(f"      expected: {expected} | got: {str(raw)[:80]}")
    results.append({"question": question, "expected": str(expected), "got": str(raw),
                    "correct": ok, "attempts": attempts, "seconds": round(secs, 1)})
    time.sleep(2)  # be gentle with the free-tier rate limit

# ---- 4. Summary ----
acc = sum(r["correct"] for r in results) / len(results)
avg_att = sum(r["attempts"] for r in results) / len(results)
avg_sec = sum(r["seconds"] for r in results) / len(results)
print(f"\nACCURACY: {acc:.0%} | avg attempts: {avg_att:.2f} | avg time: {avg_sec:.1f}s")
json.dump(results, open("eval_results.json", "w"), indent=2)