import unittest

from tools.baseline_coverage import coverage


class CoverageTests(unittest.TestCase):
    def test_retries_and_missing(self):
        def row(r, ok):
            return dict(case_id="a", run_id="baseline", suite_hash="h",
                        repeat_index=r, result={"ok": ok})
        records = [row(0, False), row(0, True), row(0, True), row(1, False)]
        self.assertEqual(coverage(records, {"a"}, "h"),
                         (4, {("a", 0)}, {("a", 1)}, {("a", 2), ("a", 3), ("a", 4)}))

    def test_reject_mixed_runs(self):
        with self.assertRaises(ValueError):
            coverage([dict(case_id="a", repeat_index=0, run_id="other")], {"a"}, "h")
