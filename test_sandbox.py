import pandas as pd
from sandbox import run_in_sandbox

df = pd.DataFrame({"a": [1, 2, 3]})
tests = {
    "normal":   "result = df['a'].sum()",
    "os":       "import os\nresult = os.listdir('.')",
    "file":     "result = open('.env').read()",
    "infinite": "while True: pass",
}

for name, code in tests.items():
    print(name, "->", run_in_sandbox(code, df, timeout=3))

assert run_in_sandbox(tests["normal"], df)[0] == "6"
assert "SecurityError" in run_in_sandbox(tests["os"], df)[1]
assert "SecurityError" in run_in_sandbox(tests["file"], df)[1]
assert "TimeoutError" in run_in_sandbox(tests["infinite"], df, timeout=3)[1]
print("ALL SANDBOX TESTS PASSED")