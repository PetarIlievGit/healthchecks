import json
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

from generator import ROOT, run_agent

REPORTS = Path(__file__).resolve().parent / "reports"

PROMPT = """You are a test reviewer agent.
The test file {test_file} was written by another AI agent to test Check.get_status and Check.get_grace_start in hc/api/models.py.
Read both files. Below is the pytest output from running the test file.

For every test function, give one verdict:
- VALID: the expected value matches the real behaviour of the code and the assertion is meaningful
- WRONG_EXPECTATION: the test fails because the test author misunderstood the code
- POSSIBLE_APP_BUG: the test fails and the code looks wrong compared to its intent
- WEAK: the test passes but would not catch a real bug

Reply with only one JSON code block: a list of objects with keys "test", "verdict", "reason" (one short sentence).

Pytest output:
{pytest_output}
"""


def run_pytest(test_file):
    result = subprocess.run(
        [sys.executable, "-m", "pytest", str(test_file), "-q", "--tb=line"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    return result.stdout


def main():
    test_file = Path(sys.argv[1]).resolve()
    model = sys.argv[2] if len(sys.argv) > 2 else "haiku"
    relative = test_file.relative_to(ROOT).as_posix()

    output = run_pytest(test_file)
    reply = run_agent(PROMPT.format(test_file=relative, pytest_output=output), model)
    match = re.search(r"```json\n(.*?)```", reply, re.DOTALL)
    verdicts = json.loads(match.group(1) if match else reply)

    REPORTS.mkdir(exist_ok=True)
    out_file = REPORTS / f"review_{test_file.stem}_by_{model}.json"
    out_file.write_text(json.dumps(verdicts, indent=2), encoding="utf-8")

    for verdict, count in Counter(v["verdict"] for v in verdicts).most_common():
        print(f"{verdict}: {count}")
    print(f"Saved {out_file}")


if __name__ == "__main__":
    main()