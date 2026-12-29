"""Offline integration tests for the documented commands."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "pickoss" / "scripts"
PACKET = ROOT / "examples" / "packet.json"
ANSWERS = ROOT / "examples" / "answers.json"


class CommandLine(unittest.TestCase):
    def invoke(self, command, *args, expected=0):
        with tempfile.TemporaryDirectory() as directory:
            result = subprocess.run(
                [sys.executable, "-B", SCRIPTS / command, *args],
                cwd=directory,
                text=True,
                capture_output=True,
                encoding="utf-8",
                timeout=10,
            )
        self.assertEqual(result.returncode, expected, result.stdout + result.stderr)
        return result

    def test_demo(self):
        r = self.invoke("review.py", PACKET, ANSWERS, "--count", "1")
        out = json.loads(r.stdout)
        self.assertEqual(out["status"], "ok")
        self.assertEqual(out["results"][0]["repo"], "pickoss-demo/page-viewer")
        self.assertEqual(out["results"][0]["rank"], 2)
        self.assertEqual(out["gaps"][0]["verdict"], "fail")

    def test_no_padding(self):
        out = json.loads(self.invoke("review.py", PACKET, ANSWERS).stdout)
        self.assertEqual((out["status"], out["unfilled"]), ("partial", 2))

    def test_incomplete_reviews_require_work(self):
        with tempfile.TemporaryDirectory() as directory:
            answers = json.loads(ANSWERS.read_text(encoding="utf-8"))
            answers["checks"].pop("pickoss-demo/comic-index")
            path = Path(directory) / "answers.json"
            path.write_text(json.dumps(answers), encoding="utf-8")
            out = json.loads(self.invoke("review.py", PACKET, path, expected=2).stdout)
            self.assertEqual(out["status"], "pending")
            self.assertEqual(out["results"], [])

    def test_missing_checks(self):
        out = json.loads(self.invoke("review.py", PACKET, PACKET, expected=2).stdout)
        self.assertEqual(out["status"], "failed")

    def test_missing_terms_rejected_before_search(self):
        result = self.invoke("pickoss.py", "search", "-q", "comics", "--must", "CBR", expected=2)
        self.assertIn("--term", result.stderr)
