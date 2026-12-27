import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from tools import review_calibration as review


class CalibrationReviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, cls.overlap = review.load()

    def test_frozen_report(self):
        text = review.report(self.rows, self.overlap)
        self.assertEqual(text + "\n", Path("calibration/review_v1.md").read_text())
        self.assertIn("| Fail | 22 | 4 | 2 |", text)
        self.assertEqual(len(review.disputed(self.rows)), 24)
        self.assertEqual(len(self.overlap), 8)
        self.assertEqual([s["label_id"] for s, _, _, j in self.rows if not j], [17, 21])

    def test_inapplicable_selections_include_agreements(self):
        flagged = [s["label_id"] for s, c, h, _ in self.rows if review.conflicts(c, h)]
        self.assertEqual(flagged, [8, 31, 32, 33, 38])

    def test_duplicate_labels_rejected(self):
        with self.assertRaises(ValueError):
            review.index([{"label_id": 1}] * 2)

    def test_first_success_only_for_exact_sample(self):
        selected = review.disputed(self.rows)[:1]
        item = selected[0][0]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "records.jsonl"
            def record(offset, ok, answer):
                return json.dumps(dict(case_id=item["case_id"],
                                       repeat_index=item["repeat_index"] + offset,
                                       result=dict(ok=ok, answer=answer))) + "\n"
            path.write_text(record(1, True, "OTHER_REPEAT") + record(0, False, "ERROR_ONLY"))
            with self.assertRaises(ValueError):
                review.show(selected, path)
            with path.open("a") as stream:
                stream.write(record(0, True, "FIRST_SUCCESS") + record(0, True, "DUPLICATE"))
            with redirect_stdout(io.StringIO()) as output:
                review.show(selected, path)
            self.assertIn("FIRST_SUCCESS", output.getvalue())
            for excluded in ["OTHER_REPEAT", "ERROR_ONLY", "DUPLICATE"]:
                self.assertNotIn(excluded, output.getvalue())

    def test_export_only_disputed_or_flagged_main_answers(self):
        import subprocess
        import sys
        sample = json.loads(Path("calibration/sample.json").read_text())
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "records.jsonl"
            with path.open("w") as out:
                for s in sample:
                    row = dict(s, result=dict(ok=True, answer=s["set"]), private="skip")
                    print(json.dumps(row), file=out)
            output = subprocess.check_output(
                [sys.executable, "tools/review_calibration.py", "--export", "--records", str(path)],
                text=True)
            rows = list(map(json.loads, output.splitlines()))
            self.assertEqual(len(rows), 28)
            self.assertTrue(all(r["answer"] == "main" for r in rows))
            self.assertEqual(set(rows[0]), {"label_id", "case_id", "repeat_index", "answer"})
