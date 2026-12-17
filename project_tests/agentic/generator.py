import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = Path(__file__).resolve().parent / "generated"

PROMPT = """You are a software testing agent.
Read the file hc/api/models.py and focus on Check.get_status and Check.get_grace_start.

Write pytest unit tests for these methods.
Design them with:
- input domain modeling: identify characteristics (status, kind, time since last ping relative to timeout and grace, last_start set or not, with_started flag) and use Base Choice Coverage
- boundary values exactly at timeout and at timeout + grace

Rules:
- create Check objects in memory without saving them to the database
- control time with freezegun
- use pytest.mark.parametrize where it fits
- every test must assert the exact returned status
- import Check from hc.api.models

Reply with only one Python code block containing the complete test file, nothing else."""

PLAIN_PROMPT = """Read the file hc/api/models.py and write pytest unit tests for Check.get_status and Check.get_grace_start.
Import Check from hc.api.models.
Reply with only one Python code block containing the complete test file, nothing else."""

def run_agent(prompt, model):
    claude = shutil.which("claude")
    result = subprocess.run(
        [claude, "-p", "--model", model, "--allowedTools", "Read,Grep,Glob"],
        input=prompt,
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    if result.returncode != 0:
        sys.exit(result.stderr)
    return result.stdout


def extract_code(text):
    match = re.search(r"```python\n(.*?)```", text, re.DOTALL)
    return match.group(1) if match else text


def main():
    model = sys.argv[1] if len(sys.argv) > 1 else "sonnet"
    variant = sys.argv[2] if len(sys.argv) > 2 else "course"
    prompt = PROMPT if variant == "course" else PLAIN_PROMPT
    OUT_DIR.mkdir(exist_ok=True)
    code = extract_code(run_agent(prompt, model))
    suffix = "" if variant == "course" else "_plain"
    out_file = OUT_DIR / f"test_status_{model}{suffix}.py"
    out_file.write_text(code, encoding="utf-8")
    print(f"Saved {out_file}")


if __name__ == "__main__":
    main()