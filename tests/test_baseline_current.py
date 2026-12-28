import json
import tempfile
import unittest
from pathlib import Path

from tools import baseline_current as b


class CurrentTests(unittest.TestCase):
    def test_exclude_old_and_failed_and_deduplicate(self):
        def row(tag, ok):
            return dict(case_id="a", repeat_index=0, run_id="baseline", suite_hash="s",
                        target_config=dict(b.CONFIG, prompt_version=tag), result=dict(ok=ok))
        records = [row("rag@7322246", True), row("rag@2623362", False),
                   row("rag@2623362", True), row("rag@2623362", True)]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "records.jsonl"
            path.write_text("".join(json.dumps(r) + "\n" for r in records))
            before = b.digest(path)
            seed = b.select(path, {"a"}, "s")
            self.assertEqual(len(seed), 1)
            self.assertEqual(seed[0]["source_record_number"], 3)
            self.assertEqual(b.digest(path), before)

    def test_resume_and_metadata(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / b.RUN
            meta = dict(suite_hash="s")
            seed = [dict(case_id="a", repeat_index=0, run_id=b.RUN, suite_hash="s",
                         target_config=b.CONFIG, result=dict(ok=True))]
            b.initialize(dest, meta, seed)
            with (dest / "records.jsonl").open("a") as f:
                print(json.dumps(dict(seed[0], repeat_index=1)), file=f)
            self.assertEqual(b.status(dest, meta, seed, {"a"}), 3)
            with self.assertRaises(SystemExit):
                b.status(dest, dict(suite_hash="x"), seed, {"a"})
