"""Count unique baseline slots without reading answer text into reports."""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from evalplatform import suite


def coverage(records, ids, fingerprint):
    expected = {(i, r) for i in ids for r in range(5)}
    seen, successful = set(), set()
    attempts = 0
    for row in records:
        slot = row["case_id"], row["repeat_index"]
        if (row["run_id"] != "baseline" or row["suite_hash"] != fingerprint
                or type(slot[1]) is not int or slot not in expected):
            raise ValueError("Unexpected run, suite, case or repeat")
        ok = row["result"]["ok"]
        if type(ok) is not bool:
            raise ValueError("Expected boolean result.ok")
        attempts += 1
        seen.add(slot)
        if ok:
            successful.add(slot)
    return attempts, successful, seen - successful, expected - seen


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--records", type=Path, default=Path("runs/baseline/records.jsonl"))
    args = parser.parse_args()
    _, fingerprint = suite.verify()
    ids = {case.id for case in suite.load("all")}
    with args.records.open() as f:
        result = coverage((json.loads(line) for line in f if line.strip()), ids, fingerprint)
    attempts, ok, failed, missing = result
    print("Attempts including retries:", attempts)
    print("Repeat | successful | failed only | never attempted")
    for r in range(5):
        print(r, *(sum(rep == r for _, rep in group) for group in (ok, failed, missing)), sep=" | ")
    print(f"Successful slots: {len(ok)}/{5*len(ids)}")
    print("Incomplete baseline" if failed or missing else "All slots have a successful response")
