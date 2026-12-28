"""Offline SQLite snapshots of append-only runner logs."""
import hashlib
import json
import re
import sqlite3
from pathlib import Path

from evalplatform import rules, suite
from evalplatform.schemas import RunRecord, TargetConfig


def connect(path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path)
    db.execute("PRAGMA foreign_keys=ON")
    db.executescript("""
    CREATE TABLE IF NOT EXISTS runs (
        id TEXT PRIMARY KEY, metadata TEXT NOT NULL, scorer TEXT NOT NULL,
        expected INTEGER NOT NULL, complete INTEGER NOT NULL DEFAULT 0);
    CREATE TABLE IF NOT EXISTS attempts (
        run TEXT REFERENCES runs(id), seq INTEGER, case_id TEXT, rep INTEGER,
        ok INTEGER, raw TEXT NOT NULL, PRIMARY KEY(run,seq));
    CREATE TABLE IF NOT EXISTS slots (
        run TEXT, case_id TEXT, rep INTEGER, seq INTEGER, split TEXT, category TEXT,
        passed INTEGER, checks TEXT, PRIMARY KEY(run,case_id,rep),
        FOREIGN KEY(run,seq) REFERENCES attempts(run,seq));
    CREATE TABLE IF NOT EXISTS accepted (
        singleton INTEGER PRIMARY KEY CHECK(singleton=1), run TEXT REFERENCES runs(id));
    """)
    return db


def scorer():
    return hashlib.sha256(Path(rules.__file__).read_bytes()).hexdigest()


def catalog():
    return {c.id: (split, c) for split in ("tuning", "holdout") for c in suite.load(split)}


def info(db, name):
    row = db.execute("SELECT metadata,scorer,expected,complete FROM runs WHERE id=?", (name,)).fetchone()
    if not row:
        raise ValueError(f"Import {name} first")
    meta = json.loads(row[0])
    if row[1] != scorer() or meta["suite_hash"] != suite.verify()[1]:
        raise ValueError("Suite or scorer changed. Use a new database and reimport both runs.")
    return meta, row[2], row[3]


def ingest(db, folder):
    folder = Path(folder)
    version, fingerprint = suite.verify()
    cases = catalog()
    meta = json.loads((folder / "meta.json").read_text())
    name, n = meta["run_id"], meta["repeats"]
    if not re.fullmatch(r"[a-zA-Z0-9_-][a-zA-Z0-9_.-]*", name) or name != folder.name:
        raise ValueError("Run ID must match the folder name")
    if meta["suite_hash"] != fingerprint or meta["suite_version"] != version:
        raise ValueError("Wrong suite")
    if type(n) is not int or n < 1 or meta["cases"] != "all":
        raise ValueError("Expected a full-suite run with positive repeats")
    config = TargetConfig(**meta["target_config"])
    data = json.dumps(meta, sort_keys=True)
    digest = scorer()
    previous = db.execute("SELECT metadata,scorer FROM runs WHERE id=?", (name,)).fetchone()
    if previous and previous != (data, digest):
        raise ValueError("Metadata or scorer changed. Refusing to merge.")
    old = [r[0] for r in db.execute("SELECT raw FROM attempts WHERE run=? ORDER BY seq", (name,))]
    lines = [line for line in (folder / "records.jsonl").read_text().splitlines() if line.strip()]
    if lines[:len(old)] != old:
        raise ValueError("Source was edited or truncated. Existing snapshot preserved.")
    if len(lines) > len(old) and db.execute("SELECT 1 FROM accepted WHERE run=?", (name,)).fetchone():
        raise ValueError("Accepted baseline is frozen")
    with db:
        db.execute("INSERT OR IGNORE INTO runs(id,metadata,scorer,expected) VALUES(?,?,?,?)",
                   (name, data, digest, n * len(cases)))
        for seq, line in enumerate(lines[len(old):], len(old)+1):
            raw = json.loads(line)
            r = RunRecord(**raw)
            if (r.run_id != name or r.suite_hash != fingerprint or r.suite_version != version
                    or r.target_config != config or r.case_id not in cases
                    or type(raw["repeat_index"]) is not int or not 0 <= r.repeat_index < n
                    or r.result is None or type(raw["result"]["ok"]) is not bool):
                raise ValueError(f"Invalid run, case, configuration or result at record {seq}")
            db.execute("INSERT INTO attempts VALUES(?,?,?,?,?,?)",
                       (name, seq, r.case_id, r.repeat_index, r.result.ok, line))
            if r.result.ok:
                split, case = cases[r.case_id]
                checks = rules.score(case, r.result)
                db.execute("INSERT OR IGNORE INTO slots VALUES(?,?,?,?,?,?,?,?)",
                           (name, r.case_id, r.repeat_index, seq, split, case.category,
                            checks["rule_pass"], json.dumps(checks)))
        db.execute("UPDATE runs SET complete=(SELECT count(*) FROM slots WHERE run=?) WHERE id=?",
                   (name, name))
    return name


def require_complete(db, name, baseline=False):
    meta, expected, count = info(db, name)
    if count != expected:
        raise ValueError(f"{name} incomplete ({count}/{expected}). No quality decision.")
    if baseline and meta["repeats"] != 5:
        raise ValueError("Baseline requires five complete repeats")
    return meta


def accept(db, name):
    require_complete(db, name, baseline=True)
    with db:
        db.execute("INSERT OR REPLACE INTO accepted VALUES(1,?)", (name,))


def accepted(db):
    row = db.execute("SELECT run FROM accepted").fetchone()
    if not row:
        raise ValueError("No accepted baseline")
    return row[0]
