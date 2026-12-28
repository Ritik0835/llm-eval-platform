import json
import unittest
from fractions import Fraction
from unittest.mock import Mock, patch

from tools import calibrate_v2 as cal


class CalibrationTests(unittest.TestCase):
    def test_threshold(self):
        self.assertEqual(cal.metrics([(True, True)]*8 + [(False, False)]*8 +
                                     [(True, False)]*2 + [(False, True)]*2),
                         (Fraction(4, 5), Fraction(3, 5)))

    def test_undefined(self):
        self.assertIsNone(cal.metrics([(True, True)]*20)[1])
        self.assertEqual(cal.metrics([]), (None, None))

    def test_parse(self):
        for value in ["true", 1, None]:
            with self.assertRaises(ValueError):
                cal.model.parse(json.dumps(dict(a=value, reason="ok")), {"a": "criterion"})
        with self.assertRaises(ValueError):
            cal.model.parse('{"reason":"text"}', {"a": "criterion"})
        self.assertFalse(cal.model.parse('{"reason":"text","a":false}', {"a": "criterion"})["overall_pass"])

    @patch("evalplatform.judge_v2.time.sleep")
    @patch("evalplatform.judge_v2.httpx.post")
    def test_invalid_and_http(self, post, sleep):
        response = Mock(status_code=200)
        post.return_value = response
        response.json.return_value = {"candidates": [{"finishReason": "STOP",
                                      "content": {"parts": [{"text": "{}"}]}}]}
        vote = cal.model.grade({}, {"a": "criterion"}, "fake")
        self.assertIsNone(vote["overall_pass"])
        self.assertEqual(len(vote["failures"]), 3)
        response.status_code = 429
        with self.assertRaises(SystemExit):
            cal.model.grade({}, {}, "fake")

    def test_invalid_is_separate(self):
        rows = [dict(label_id=i, case_id=str(i), overall_pass=bool(i%2), checks={}) for i in range(20)]
        votes = [dict(r) for r in rows]
        votes[0]["overall_pass"] = None
        report = cal.report(rows, votes)
        self.assertIn("95.0%", report)
        self.assertIn("| Fail | 0 | 9 | 1 |", report)
        self.assertIn("Parsed only (19 answers)", report)

    def test_incomplete(self):
        with self.assertRaises(ValueError):
            cal.report([], [])
