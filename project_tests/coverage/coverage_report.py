import ast
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TARGET = ROOT / "hc" / "api" / "models.py"
REPORTS = Path(__file__).resolve().parent / "reports"
FUNCTIONS = {"get_status", "get_grace_start"}


def function_ranges():
    tree = ast.parse(TARGET.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef) and node.name == "Check":
            for item in node.body:
                if isinstance(item, ast.FunctionDef) and item.name in FUNCTIONS:
                    yield item.name, item.lineno + 1, item.end_lineno


def main():
    test_path = sys.argv[1]
    REPORTS.mkdir(exist_ok=True)
    raw_file = REPORTS / f"raw_{Path(test_path).stem}.json"
    subprocess.run(
        [
            sys.executable, "-m", "pytest", test_path, "-q", "-p", "no:cacheprovider",
            "--cov=hc.api", "--cov-branch", f"--cov-report=json:{raw_file}",
        ],
        cwd=ROOT,
        capture_output=True,
    )

    files = json.loads(raw_file.read_text(encoding="utf-8"))["files"]
    data = next(v for k, v in files.items() if k.replace("\\", "/").endswith("hc/api/models.py"))

    summary = {}
    for name, start, end in function_ranges():
        inside = lambda line: start <= line <= end
        run_lines = [l for l in data["executed_lines"] if inside(l)]
        missed_lines = [l for l in data["missing_lines"] if inside(l)]
        run_branches = [b for b in data["executed_branches"] if inside(b[0])]
        missed_branches = [b for b in data["missing_branches"] if inside(b[0])]
        total_lines = len(run_lines) + len(missed_lines)
        total_branches = len(run_branches) + len(missed_branches)
        summary[name] = {
            "lines": f"{len(run_lines)}/{total_lines}",
            "branches": f"{len(run_branches)}/{total_branches}",
            "missed_lines": missed_lines,
            "missed_branches": missed_branches,
        }
        print(f"{name}: lines {len(run_lines)}/{total_lines}, branches {len(run_branches)}/{total_branches}")
        if missed_lines:
            print(f"  missed lines: {missed_lines}")
        if missed_branches:
            print(f"  missed branches: {missed_branches}")

    out_file = REPORTS / f"coverage_{Path(test_path).stem}.json"
    out_file.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    raw_file.unlink()
    print(f"Saved {out_file}")


if __name__ == "__main__":
    main()