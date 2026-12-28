import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools import recover_baseline as recovery


class RecoveryTests(unittest.TestCase):
    def test_snapshot_keeps_initial_attempts(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            backup = root / "backup"
            (root / "meta.json").write_text("{}")
            records = root / "records.jsonl"
            records.write_text("first\n")
            recovery.snapshot(root, backup)
            records.write_text("first\nsecond\n")
            recovery.snapshot(root, backup)
            self.assertEqual((backup / records.name).read_text(), "first\n")
            records.write_text("changed\n")
            with self.assertRaises(SystemExit):
                recovery.snapshot(root, backup)

    def test_config_and_history(self):
        cfg = dict(model="openai/gpt-oss-120b", chunk_size=400, top_k=8, rerank=True,
                   prompt_version="rag@old")
        meta = dict(run_id="baseline", cases="all", repeats=5, suite_hash="hash",
                    target_config=cfg, rag_commit="old", code_fingerprint="abc",
                    rag_url=recovery.runner.rag_adapter.BASE_URL)
        with tempfile.TemporaryDirectory() as tmp, patch.object(
                recovery.runner, "git", side_effect=["new", ""] * 3), patch.object(
                recovery.runner, "fingerprint", return_value="abc"):
            root = Path(tmp)
            (root / "meta.json").write_text(json.dumps(meta))
            rows = [{"target_config": cfg}]
            with self.assertRaises(SystemExit):
                recovery.preflight(root, root, rows, "hash")
            (root / "amendments.jsonl").write_text(json.dumps(
                dict(accepts_commit="new", code_fingerprint="abc")))
            recovery.preflight(root, root, rows, "hash")
            cfg["top_k"] = 3
            with self.assertRaises(SystemExit):
                recovery.preflight(root, root, rows, "hash")
