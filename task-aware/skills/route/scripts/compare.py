"""Compare paired Task-Aware trials from JSONL. Uses only Python's standard library."""
import argparse
from collections import defaultdict
import json
import math
import sys


def summarize(rows):
    pairs = defaultdict(dict)
    for line, row in enumerate(rows, 1):
        if not isinstance(row, dict):
            raise ValueError(f"line {line}: expected a JSON object")
        for key in ("case", "stratum", "unit"):
            if not isinstance(row.get(key), str) or not row[key].strip():
                raise ValueError(f"line {line}: missing {key}")
        arm = row.get("arm")
        if arm not in ("A", "B") or arm in pairs[row["case"]]:
            raise ValueError(f"line {line}: invalid or duplicate arm")
        for key in ("passed", "regressed"):
            if type(row.get(key)) is not bool:
                raise ValueError(f"line {line}: expected boolean {key}")
        for key in ("usage", "seconds"):
            value = row.get(key)
            if value is not None and (type(value) not in (int, float)
                                      or not math.isfinite(value) or value < 0):
                raise ValueError(f"line {line}: invalid {key}")
        pairs[row["case"]][arm] = row

    groups = defaultdict(list)
    if not pairs:
        raise ValueError("no trials")
    for case, arms in pairs.items():
        if set(arms) != {"A", "B"}:
            raise ValueError(f"{case}: expected both arms")
        a, b = arms["A"], arms["B"]
        if (a["stratum"], a["unit"]) != (b["stratum"], b["unit"]):
            raise ValueError(f"{case}: stratum and usage unit must match")
        groups[a["stratum"], a["unit"]].append(arms)

    result = []
    for (stratum, unit), trials in sorted(groups.items()):
        group = {"stratum": stratum, "unit": unit, "pairs": len(trials)}
        for arm in ("A", "B"):
            samples = [trial[arm] for trial in trials]
            passed = sum(row["passed"] for row in samples)
            usage = [row.get("usage") for row in samples]
            times = [row.get("seconds") for row in samples]
            group[arm] = {
                "passed": passed,
                "regressed": sum(row["regressed"] for row in samples),
                "missing_usage": usage.count(None),
                "usage_per_pass": sum(usage) / passed if passed and None not in usage else None,
                "mean_seconds": sum(times) / len(times) if None not in times else None,
            }
        group["only_A_passed"] = sum(t["A"]["passed"] and not t["B"]["passed"] for t in trials)
        group["only_B_passed"] = sum(t["B"]["passed"] and not t["A"]["passed"] for t in trials)
        result.append(group)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("jsonl", type=argparse.FileType("r", encoding="utf-8"))
    args = parser.parse_args()
    try:
        with args.jsonl as source:
            report = summarize(json.loads(line) for line in source if line.strip())
        print(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False))
    except ValueError as exc:
        sys.exit(str(exc))
