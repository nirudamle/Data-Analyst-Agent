import os
import subprocess
import sys
import tempfile

BLOCKED = [
    "import os", "import sys", "import subprocess", "import shutil",
    "import socket", "import requests", "import urllib", "import pathlib",
    "__import__", "open(", "eval(", "exec(", "compile(", "globals(", "getattr(",
    "to_csv", "to_pickle", "to_excel", "read_csv", "read_pickle",
]

RUNNER = """
import sys
import pandas as pd
import numpy as np
df = pd.read_pickle(sys.argv[1])
scope = {"df": df, "pd": pd, "np": np}
exec(open(sys.argv[2]).read(), scope)
print("__RESULT__" + str(scope["result"]))
"""


def run_in_sandbox(code, df, timeout=15):
    """Returns (result, error). One of them is None."""
    for bad in BLOCKED:
        if bad in code:
            return None, f"SecurityError: blocked pattern '{bad}' in generated code"

    with tempfile.TemporaryDirectory() as tmp:
        data_path = os.path.join(tmp, "data.pkl")
        code_path = os.path.join(tmp, "code.py")
        runner_path = os.path.join(tmp, "runner.py")
        df.to_pickle(data_path)
        open(code_path, "w").write(code)
        open(runner_path, "w").write(RUNNER)

        try:
            p = subprocess.run(
                [sys.executable, runner_path, data_path, code_path],
                capture_output=True, text=True, timeout=timeout, cwd=tmp,
            )
        except subprocess.TimeoutExpired:
            return None, f"TimeoutError: code ran longer than {timeout} seconds"

    if p.returncode != 0:
        last = p.stderr.strip().splitlines()[-1] if p.stderr.strip() else "unknown error"
        return None, last
    if "__RESULT__" not in p.stdout:
        return None, "Code did not set `result`"
    return p.stdout.split("__RESULT__", 1)[1].strip(), None