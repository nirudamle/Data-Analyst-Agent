# test_sandbox.py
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