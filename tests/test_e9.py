import io
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

from evalplatform import store, suite
from tools import e9_bm25 as run, e9_report, e9_worker, eval_runs


class E9(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.db = store.connect(":memory:")
        self.addCleanup(self.db.close)

    def test_bm25_order(self):
        retrieval = Mock()
        retrieval.bm25_search.return_value = list(reversed(range(8)))
        hits = e9_worker.retrieve("q", retrieval, "idx", dict(enumerate("abcdefgh")))
        retrieval.bm25_search.assert_called_once_with("q", "idx", 8)
        self.assertEqual("".join(hits), "hgfedcba")

    def test_rate_limit(self):
        err = RuntimeError("do not print this")
        err.response = SimpleNamespace(status_code=429, headers={"Retry-After": "895"})
        gen = Mock()
        gen.requests.RequestException = RuntimeError
        gen.answer_question.side_effect = err
        data = e9_worker.predict("q", [], gen)
        self.assertEqual(data, dict(ok=False, http_status=429, error="RuntimeError", retry_after=895))

    def test_resume(self):
        version, digest = suite.verify()
        meta = dict(run_id=run.NAME, suite_version=version, suite_hash=digest,
                    cases="all", repeats=3, target_config=run.CANDIDATE)
        folder = self.root / run.NAME
        jobs = run.pending(folder, meta)
        self.assertEqual(len(jobs), 300)
        def worker(result):
            lines = [dict(model=run.CONFIG["model"], key=True), dict(ids=list(range(8)), result=result)]
            return SimpleNamespace(stdin=io.StringIO(), stdout=io.StringIO("\n".join(map(json.dumps, lines))))
        run.collect(worker({}), jobs, folder, meta, False)
        self.assertFalse(folder.exists())
        with self.assertRaisesRegex(SystemExit, "895"):
            run.collect(worker(dict(ok=False, http_status=429, retry_after=895)), jobs, folder, meta, True)
        jobs = run.pending(folder, meta)
        self.assertEqual(jobs[0][2], 2)
        run.collect(worker(dict(ok=True, answer="test", refused=False)), jobs[:1], folder, meta, True)
        self.assertEqual(len(run.pending(folder, meta)), 299)
        store.ingest(self.db, folder)
        with self.assertRaisesRegex(ValueError, "incomplete"):
            store.require_complete(self.db, run.NAME)

    def test_reports(self):
        for name, n, cfg in [(run.RUN, 5, run.CONFIG), (run.NAME, 3, run.CANDIDATE)]:
            folder = eval_runs.fixture(self.root, name, n, n == 3)
            for file in folder.iterdir():
                rows = [json.loads(line) for line in file.read_text().splitlines()]
                for row in rows:
                    row["target_config"] = cfg
                    if file.name == "meta.json":
                        row.update(code_fingerprint="same", retrieval="bm25" if n == 3 else "hybrid",
                                   abstention="generator" if n == 3 else "threshold")
                file.write_text("".join(json.dumps(row)+"\n" for row in rows))
            store.ingest(self.db, folder)
        store.accept(self.db, run.RUN)
        tuning = e9_report.render(self.db, "tuning")
        self.assertIn("95.83% | 0.00% | -95.83 | 12.50", tuning)
        self.assertIn("cite-004", tuning)
        self.assertNotIn("cite-004", e9_report.render(self.db, "holdout"))
