import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest

from l5x_linter.cli import main
from tests.helpers import ROOT


def run(*argv):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = main(list(argv))
    return code, out.getvalue()


class CliTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        subprocess.run([sys.executable, str(ROOT / "tools" / "gen_samples.py"), cls.tmp.name],
                       check=True, capture_output=True)
        cls.demo = os.path.join(cls.tmp.name, "demo_line.L5X")
        cls.clean = os.path.join(cls.tmp.name, "clean.L5X")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_clean_exit_0(self):
        code, out = run("check", self.clean)
        self.assertEqual(code, 0)
        self.assertEqual(out.strip(), "findings: 0 error, 0 warning, 0 info")

    def test_demo_exit_1(self):
        code, out = run("check", self.demo)
        self.assertEqual(code, 1)
        self.assertIn("L5X031 warning  MainProgram/MainRoutine rung 2  rung has no comment", out)

    def test_bad_dtd_exit_2(self):
        code, out = run("check", os.path.join(self.tmp.name, "bad_dtd.L5X"))
        self.assertEqual(code, 2)
        self.assertTrue(out.startswith("L5X090 error"))
        self.assertEqual(run("stats", os.path.join(self.tmp.name, "bad_dtd.L5X"))[0], 2)

    def test_missing_file_exit_2(self):
        code, out = run("check", os.path.join(self.tmp.name, "nope.L5X"), "--format", "json")
        self.assertEqual(code, 2)
        self.assertEqual(json.loads(out)["findings"][0]["id"], "L5X090")
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as cm:
            main(["check"])
        self.assertEqual(cm.exception.code, 2)

    def test_json_counts_match(self):
        code, out = run("check", self.demo, "--format", "json")
        data = json.loads(out)
        self.assertEqual(code, 1)
        self.assertEqual(data["counts"], {"error": 6, "warning": 12, "info": 2})
        for sev, n in data["counts"].items():
            self.assertEqual(sum(1 for f in data["findings"] if f["severity"] == sev), n)
        self.assertEqual(set(data["findings"][0]), {"id", "severity", "location", "message"})

    def test_min_severity_error(self):
        code, out = run("check", self.demo, "--format", "json", "--min-severity", "error")
        data = json.loads(out)
        self.assertEqual(code, 1)
        self.assertEqual(data["counts"], {"error": 6, "warning": 0, "info": 0})
        self.assertTrue(all(f["severity"] == "error" for f in data["findings"]))


if __name__ == "__main__":
    unittest.main()
