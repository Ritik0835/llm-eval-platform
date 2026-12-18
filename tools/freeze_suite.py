import datetime
import hashlib
import sys
from pathlib import Path

TUNING = Path("suite/v1/cases.jsonl")
HOLDOUT = Path("suite/holdout/cases.jsonl")
OUT = Path("suite/v1/SUITE_HASH.txt")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def compute():
    t = TUNING.read_bytes()
    h = HOLDOUT.read_bytes()
    return {
        "tuning_sha256": sha(t),
        "holdout_sha256": sha(h),
        "suite_sha256": sha(t + h),
        "tuning_cases": str(t.count(b"\n")),
        "holdout_cases": str(h.count(b"\n")),
    }


mode = sys.argv[1] if len(sys.argv) > 1 else ""

if mode == "write":
    if OUT.exists():
        raise SystemExit("SUITE_HASH.txt exists. The suite is frozen; make v1.1 instead.")
    values = compute()
    lines = ["suite_version: 1.0", "frozen_on: " + datetime.date.today().isoformat()]
    lines += [k + ": " + v for k, v in values.items()]
    OUT.write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
elif mode == "check":
    stored = dict(
        line.split(": ", 1) for line in OUT.read_text().splitlines() if ": " in line
    )
    current = compute()
    bad = [k for k in current if stored.get(k) != current[k]]
    if bad:
        print("MISMATCH in:", bad)
        raise SystemExit(1)
    print("OK: suite matches version", stored["suite_version"])
else:
    raise SystemExit("usage: python tools/freeze_suite.py write|check")
