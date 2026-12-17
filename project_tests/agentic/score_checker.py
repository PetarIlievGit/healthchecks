import json
import sys
from pathlib import Path

PLANTED = {
    "test_new_check_is_reported_as_up": "WRONG_EXPECTATION",
    "test_check_is_still_up_exactly_at_timeout": "WRONG_EXPECTATION",
    "test_status_after_long_silence": "WEAK",
    "test_paused_check_stays_paused_after_timeout": "WEAK",
    "test_grace_start_for_cron_check": "WEAK",
}


def main():
    verdicts = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    found = {}
    false_alarms = []
    for v in verdicts:
        planted = next((name for name in PLANTED if name in v["test"]), None)
        if planted:
            found[planted] = v["verdict"]
        elif v["verdict"] != "VALID":
            false_alarms.append(f"{v['test']}: {v['verdict']}")

    caught = sum(1 for name in PLANTED if found.get(name, "VALID") != "VALID")
    exact = sum(1 for name, expected in PLANTED.items() if found.get(name) == expected)
    for name, expected in PLANTED.items():
        print(f"{name}: expected {expected}, got {found.get(name, 'MISSING')}")
    print(f"\nCaught: {caught}/{len(PLANTED)}")
    print(f"Correct category: {exact}/{len(PLANTED)}")
    print(f"False alarms on good tests: {len(false_alarms)}")
    for alarm in false_alarms:
        print(f"  {alarm}")


if __name__ == "__main__":
    main()