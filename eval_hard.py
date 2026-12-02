import re, time
import numpy as np
import pandas as pd
from agent import answer_question
import sys
from rag import build_index

rng = np.random.default_rng(7)
n = 400
data = pd.DataFrame({
    "ord_dt": (pd.to_datetime("2024-01-01") + pd.to_timedelta(rng.integers(0, 365, n), unit="D")).strftime("%Y-%m-%d"),
    "cat_cd": rng.choice(["A1", "B2", "C3"], n),
    "rgn_cd": rng.choice([1, 2, 3, 4], n),
    "qty": rng.integers(1, 10, n),
    "gross_amt": rng.integers(500, 20000, n),
    "disc_pct": rng.choice([0, 5, 10, 20], n),
    "ret_flag": rng.choice([0, 1], n, p=[0.85, 0.15]),
})
data.to_csv("eval_hard_data.csv", index=False)

# Business definitions (will become the data dictionary for RAG)
REGIONS = {1: "North", 2: "South", 3: "East", 4: "West"}
ok = data[data["ret_flag"] == 0]
net = ok["gross_amt"] * (1 - ok["disc_pct"] / 100)

cases = [
    ("What is the total net revenue?", round(float(net.sum()), 2)),
    ("Which region name had the highest net revenue?", REGIONS[int(net.groupby(ok["rgn_cd"]).sum().idxmax())]),
    ("What is the net revenue for the West region?", round(float(net[ok["rgn_cd"] == 4].sum()), 2)),
    ("What percentage of orders were returned?", round(float(data["ret_flag"].mean() * 100), 2)),
    ("What is the average discount percent on non-returned orders?", round(float(ok["disc_pct"].mean()), 2)),
    ("How many returned orders were in the East region?", int(((data["ret_flag"] == 1) & (data["rgn_cd"] == 3)).sum())),
]


def is_correct(expected, raw):
    if raw is None:
        return False
    if isinstance(expected, str):
        return expected.lower() in raw.lower()
    nums = [float(x.replace(",", "")) for x in re.findall(r"-?\d[\d,]*\.?\d*", raw) if any(c.isdigit() for c in x)]
    return any(abs(v - expected) <= max(0.01, abs(expected) * 0.005) for v in nums)

USE_RAG = "rag" in sys.argv
index = build_index(open("data_dictionary.txt").read()) if USE_RAG else None
print("MODE:", "WITH RAG" if USE_RAG else "BASELINE (no RAG)")

passed = 0
for q, expected in cases:
    try:
        out = answer_question(data, q, index)
        good = is_correct(expected, out["raw_result"])
        got = out["raw_result"]
    except Exception as e:
        good, got = False, f"CRASH: {e}"
    passed += good
    print(f"{'PASS' if good else 'FAIL'} | {q}")
    if not good:
        print(f"      expected: {expected} | got: {str(got)[:80]}")
    time.sleep(2)

print(f"\nHARD ACCURACY: {passed}/{len(cases)} = {passed/len(cases):.0%}")