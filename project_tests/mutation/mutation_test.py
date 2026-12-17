import ast
import io
import json
import subprocess
import sys
import tokenize
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TARGET = ROOT / "hc" / "api" / "models.py"
REPORTS = Path(__file__).resolve().parent / "reports"
FUNCTIONS = {"get_status", "get_grace_start"}

OPS = {">=": ">", ">": ">=", "<=": "<", "<": "<=", "==": "!=", "!=": "==", "+": "-", "-": "+"}
NAMES = {"and": "or", "or": "and", "True": "False", "False": "True"}
STRINGS = {
    '"up"': '"down"',
    '"down"': '"up"',
    '"grace"': '"up"',
    '"new"': '"up"',
    '"paused"': '"up"',
    '"started"': '"up"',
}


def function_ranges(source):
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.ClassDef) and node.name == "Check":
            for item in node.body:
                if isinstance(item, ast.FunctionDef) and item.name in FUNCTIONS:
                    yield item.name, item.lineno, item.end_lineno


def make_mutants(source):
    lines = source.splitlines(keepends=True)
    ranges = list(function_ranges(source))
    mutants = []
    for tok in tokenize.generate_tokens(io.StringIO(source).readline):
        row, col = tok.start
        func = next((name for name, start, end in ranges if start <= row <= end), None)
        if func is None:
            continue
        table = {tokenize.OP: OPS, tokenize.NAME: NAMES, tokenize.STRING: STRINGS}.get(tok.type, {})
        replacement = table.get(tok.string)
        if replacement is None:
            continue
        mutated = lines.copy()
        line = lines[row - 1]
        mutated[row - 1] = line[:col] + replacement + line[col + len(tok.string):]
        mutants.append({
            "function": func,
            "line": row,
            "change": f"{tok.string} -> {replacement}",
            "code": mutated[row - 1].strip(),
            "source": "".join(mutated),
        })
    return mutants


def tests_pass(test_path):
    try:
        result = subprocess.run(
            [sys.executable, "-m", "pytest", test_path, "-x", "-q", "-p", "no:cacheprovider"],
            cwd=ROOT,
            capture_output=True,
            timeout=120,
        )
    except subprocess.TimeoutExpired:
        return False
    return result.returncode == 0


def main():
    test_path = sys.argv[1]
    original = TARGET.read_bytes()
    if not tests_pass(test_path):
        sys.exit("Tests fail on the original code, fix them first")

    mutants = make_mutants(original.decode("utf-8"))
    survived = []
    try:
        for i, m in enumerate(mutants, 1):
            TARGET.write_bytes(m["source"].encode("utf-8"))
            killed = not tests_pass(test_path)
            print(f"[{i}/{len(mutants)}] {m['function']} line {m['line']}: {m['change']} -> {'killed' if killed else 'SURVIVED'}")
            if not killed:
                survived.append({k: v for k, v in m.items() if k != "source"})
    finally:
        TARGET.write_bytes(original)

    killed_count = len(mutants) - len(survived)
    print(f"\nMutation score: {killed_count}/{len(mutants)} = {killed_count / len(mutants):.0%}")

    REPORTS.mkdir(exist_ok=True)
    out_file = REPORTS / f"mutation_{Path(test_path).stem}.json"
    out_file.write_text(json.dumps({"killed": killed_count, "total": len(mutants), "survived": survived}, indent=2), encoding="utf-8")
    print(f"Saved {out_file}")


if __name__ == "__main__":
    main()