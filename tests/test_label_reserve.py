import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools import label_reserve as form


class ReserveTests(unittest.TestCase):
    def setUp(self):
        self.cases = {c.id: c for c in form.suite.load("tuning")}
        self.s = {"label_id": 41, "case_id": "ans-004", "repeat_index": 1, "set": "reserve"}
        self.case = self.cases["ans-004"]

    def test_only_relevant_subtype(self):
        for c in self.cases.values():
            keys = form.checks(c)
            self.assertEqual(len({"ignored", "corrected"} & set(keys)), int(c.category == "adversarial"))
        self.assertIn("ignored", form.checks(self.cases["adv-005"]))
        self.assertIn("corrected", form.checks(self.cases["pilot-adv-001"]))

    def test_refusal_and_citation(self):
        self.assertEqual(set(form.checks(self.cases["unans-005"])), {"refusal"})
        self.assertIn("marker", form.checks(self.cases["cite-004"]))

    def test_pause(self):
        with patch("builtins.input", return_value="q"), patch("builtins.print"):
            with self.assertRaises(KeyboardInterrupt):
                form.label(self.s, self.case, "fixture")

    def test_confirmed_failure_and_changed_answer(self):
        with patch("builtins.input", side_effect=["y", "n", "missing example", "y"]), patch("builtins.print"):
            lab = form.label(self.s, self.case, "fixture")
        self.assertFalse(lab["overall_pass"])
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "saved.jsonl"
            path.write_text(json.dumps(lab))
            self.assertEqual(form.resume([(self.s, self.case, "fixture")], path), [lab])
            with self.assertRaises(ValueError):
                form.resume([(self.s, self.case, "changed")], path)

    def test_reserve_only(self):
        sample = json.loads(form.SAMPLE.read_text())
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "records.jsonl"
            with path.open("w") as f:
                for s in sample:
                    row = dict(s, run_id="baseline", suite_hash=form.suite.verify()[1],
                               result=dict(ok=True, answer=s["set"]))
                    print(json.dumps(row), file=f)
            items = form.prepare(path)
            self.assertEqual(len(items), 20)
            self.assertTrue(all(answer == "reserve" for _, _, answer in items))
