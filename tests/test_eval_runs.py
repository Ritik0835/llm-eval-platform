import json
import tempfile
import unittest
from fractions import Fraction
from pathlib import Path

from evalplatform import report, store
from evalplatform.compare import compare, groups
from tools.eval_runs import fixture


class RunTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.db = store.connect(self.root / "test.sqlite")
        self.addCleanup(self.db.close)
        self.base = fixture(self.root, "base", 5)
        self.path = self.base / "records.jsonl"

    def test_partial_resume_and_duplicate(self):
        raw = self.path.read_text()
        first = raw.splitlines()[0] + "\n"
        self.path.write_text(first)
        for _ in range(2):
            store.ingest(self.db, self.base)
        self.assertIn("1/500", report.render(self.db, "base"))
        with self.assertRaises(ValueError):
            store.accept(self.db, "base")
        with self.assertRaises(ValueError):
            groups(self.db, "base", "tuning", True)
        self.path.write_text(raw + first)
        store.ingest(self.db, self.base)
        self.assertEqual(store.info(self.db, "base")[2], 500)
        self.assertEqual(self.db.execute("SELECT count(*) FROM attempts").fetchone()[0], 501)

    def test_failed_then_successful(self):
        first = self.path.read_text().splitlines()[0]
        failed = json.loads(first)
        failed["result"]["ok"] = False
        self.path.write_text(json.dumps(failed) + "\n" + first)
        store.ingest(self.db, self.base)
        self.assertIn("2 attempts · 1 failed", report.render(self.db, "base"))
        self.assertEqual(store.info(self.db, "base")[2], 1)

    def test_atomic_rejection(self):
        first = self.path.read_text().splitlines()[0]
        for edits in [dict(suite_hash="bad"), dict(repeat_index=5), dict(case_id="other"),
                      dict(run_id="different")]:
            self.path.write_text(first + "\n" + json.dumps(dict(json.loads(first), **edits)))
            with self.assertRaises(ValueError):
                store.ingest(self.db, self.base)
            self.assertEqual(self.db.execute("SELECT count(*) FROM runs").fetchone()[0], 0)

    def test_source_is_append_only(self):
        store.ingest(self.db, self.base)
        self.path.write_text("")
        with self.assertRaises(ValueError):
            store.ingest(self.db, self.base)
        self.assertEqual(store.info(self.db, "base")[2], 500)

    def test_accepted_frozen(self):
        store.ingest(self.db, self.base)
        store.accept(self.db, "base")
        self.path.write_text(self.path.read_text() * 2)
        with self.assertRaises(ValueError):
            store.ingest(self.db, self.base)

    def test_noise_and_regression(self):
        store.ingest(self.db, self.base)
        store.accept(self.db, "base")
        store.ingest(self.db, fixture(self.root, "candidate", 3, True))
        with self.assertRaises(ValueError):
            store.accept(self.db, "candidate")
        self.assertEqual(store.accepted(self.db), "base")
        rows = compare(self.db, "candidate")
        self.assertTrue(rows["citation-required"]["regression"])
        self.assertIn("cite-004", rows["citation-required"]["lost"])
        self.assertFalse(any(r["regression"] for r in compare(self.db, "candidate", "holdout").values()))
        self.assertIn("Range (pp)", report.render(self.db, "base", "noise"))
        text = report.render(self.db, "candidate", "compare")
        self.assertIn("Token total unavailable", text)
        self.assertNotIn("hold-", text)
        self.assertIn("YES", text)

    def test_equality_is_not_regression(self):
        from unittest.mock import patch
        def sample(rate):
            return {"cat": dict(avg=rate, band=Fraction(1,10), majority={})}
        with patch("evalplatform.compare.store.accepted", return_value="base"), patch(
                "evalplatform.compare.groups", side_effect=[sample(Fraction(9,10)), sample(Fraction(8,10))]):
            self.assertFalse(compare(self.db, "other")["cat"]["regression"])

    def test_incomplete_candidate(self):
        store.ingest(self.db, self.base)
        store.accept(self.db, "base")
        folder = fixture(self.root, "partial", 3)
        (folder / "records.jsonl").write_text("")
        store.ingest(self.db, folder)
        with self.assertRaises(ValueError):
            compare(self.db, "partial")
