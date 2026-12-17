import json
import sys
from pathlib import Path

from generator import OUT_DIR, ROOT, extract_code, run_agent

PROMPT = """You are a software testing agent.
You wrote the test file {test_file} for Check.get_status and Check.get_grace_start in hc/api/models.py.
A reviewer agent found problems in these tests:

{problems}

Read hc/api/models.py and the test file again. Fix only these tests so their expected values match the real behaviour of the code. Keep every other test unchanged.

Reply with only one Python code block containing the complete corrected test file, nothing else."""


def main():
    test_file = Path(sys.argv[1]).resolve()
    report_file = Path(sys.argv[2]).resolve()
    model = sys.argv[3] if len(sys.argv) > 3 else "sonnet"

    verdicts = json.loads(report_file.read_text(encoding="utf-8"))
    problems = "\n".join(
        f"- {v['test']}: {v['reason']}" for v in verdicts if v["verdict"] != "VALID"
    )
    if not problems:
        print("Nothing to repair")
        return

    relative = test_file.relative_to(ROOT).as_posix()
    reply = run_agent(PROMPT.format(test_file=relative, problems=problems), model)
    out_file = OUT_DIR / f"{test_file.stem}_repaired.py"
    out_file.write_text(extract_code(reply), encoding="utf-8")
    print(f"Saved {out_file}")


if __name__ == "__main__":
    main()