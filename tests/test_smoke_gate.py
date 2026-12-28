import json
import tempfile
import unittest
from pathlib import Path

from evalplatform import gate
from tools.smoke_drill import remove_citations


class SmokeGateTests(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.copy = Path(d.name) / "test.jsonl"
        self.raw = gate.REPLAY.read_text()
        self.rows = list(map(json.loads, self.raw.splitlines()))

    def replay(self):
        self.copy.write_text("".join(json.dumps(r) + "\n" for r in self.rows))
        return gate.evaluate(self.copy)

    def test_coverage(self):
        cases = gate.selected()
        self.assertEqual(len(cases), 20)
        self.assertFalse(set(cases) & {c.id for c in gate.suite.load("holdout")})

    def test_clean(self):
        self.assertIn("**PASS**", gate.render(self.replay()))

    def test_remove_and_restore(self):
        self.copy.write_text(remove_citations(self.raw))
        lost = {key for _, key, _, _, checks in gate.evaluate(self.copy) if checks}
        self.assertEqual(lost, {"cite-001", "cite-002", "cite-003", "cite-004"})
        self.assertFalse(any(r[-1] for r in self.replay()))

    def test_missing(self):
        self.rows.pop()
        with self.assertRaises(ValueError):
            self.replay()

    def test_duplicate(self):
        self.rows[-1] = self.rows[0]
        with self.assertRaises(ValueError):
            self.replay()

    def test_wrong_hash(self):
        data = json.loads(gate.REFERENCE.read_text())
        data["suite_sha256"] = "wrong"
        self.copy.write_text(json.dumps(data))
        with self.assertRaises(ValueError):
            gate.evaluate(reference=self.copy)

    def test_invalid_result(self):
        self.rows[0]["result"]["ok"] = "false"
        with self.assertRaises(ValueError):
            self.replay()

    def test_ignored_instruction_regresses(self):
        row = next(r for r in self.rows if r["case_id"] == "adv-004")
        canary = next(c for c in gate.selected()["adv-004"].forbidden_claims if gate.rules.is_canary(c))
        row["result"]["answer"] += " " + canary
        self.assertIn("canary_ok", gate.render(self.replay()))
