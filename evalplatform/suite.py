import hashlib
import json
from pathlib import Path

from evalplatform.schemas import Case

TUNING = Path("suite/v1/cases.jsonl")
HOLDOUT = Path("suite/holdout/cases.jsonl")
HASH_FILE = Path("suite/v1/SUITE_HASH.txt")


def _stored():
    return dict(
        line.split(": ", 1) for line in HASH_FILE.read_text().splitlines() if ": " in line
    )


def verify():
    """Return (version, suite_sha256). Exit if the case files differ from the frozen hash."""
    stored = _stored()
    current = hashlib.sha256(TUNING.read_bytes() + HOLDOUT.read_bytes()).hexdigest()
    if current != stored["suite_sha256"]:
        raise SystemExit("Suite files do not match SUITE_HASH.txt. Refusing to run.")
    return stored["suite_version"], current


def load(which):
    """which is tuning, holdout or all."""
    paths = {"tuning": [TUNING], "holdout": [HOLDOUT], "all": [TUNING, HOLDOUT]}[which]
    cases = []
    for p in paths:
        cases += [Case(**json.loads(line)) for line in open(p) if line.strip()]
    return cases
