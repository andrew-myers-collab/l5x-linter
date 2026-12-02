import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tests.helpers import ROOT

GEN = str(ROOT / "tools" / "gen_samples.py")

# The exact findings planted in samples/demo_line.L5X. The README lists the same set.
EXPECTED = [
    ("L5X001", "warning", "Packaging/Local_Count"),
    ("L5X001", "warning", "Spare_Bool"),
    ("L5X002", "info", "HMI_Setpoint"),
    ("L5X010", "warning", "Motor__Speed"),
    ("L5X010", "warning", "tank_temp"),
    ("L5X011", "error", "Conveyor_Infeed_Photo_Eye_Block_Delay_Tmr"),
    ("L5X012", "error", "LINE_SPEED"),
    ("L5X020", "error", "Low_Flow_Alm"),
    ("L5X020", "error", "Tank_Level_Alm/H"),
    ("L5X030", "warning", "MainProgram/Conveyor"),
    ("L5X031", "warning", "MainProgram/Conveyor rung 1"),
    ("L5X031", "warning", "MainProgram/Conveyor rung 2"),
    ("L5X031", "warning", "MainProgram/Conveyor rung 3"),
    ("L5X031", "warning", "MainProgram/MainRoutine rung 2"),
    ("L5X031", "warning", "MainProgram/MainRoutine rung 5"),
    ("L5X032", "warning", "MainProgram/Conveyor"),
    ("L5X033", "warning", "Packaging"),
    ("L5X040", "error", "Bad_Alias"),
    ("L5X041", "error", "MainProgram/Conveyor rung 2"),
    ("L5X091", "info", "MainProgram/Sequence"),
]


def generate(out_dir):
    subprocess.run([sys.executable, GEN, out_dir], check=True, capture_output=True)
    return {p.name: p.read_bytes() for p in sorted(Path(out_dir).iterdir())}


class SampleTests(unittest.TestCase):
    def test_generator_deterministic(self):
        with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
            first, second = generate(a), generate(b)
        self.assertEqual(sorted(first), ["bad_dtd.L5X", "clean.L5X", "demo_line.L5X", "rules.json"])
        self.assertEqual(first, second)

    def test_demo_counts(self):
        with tempfile.TemporaryDirectory() as d:
            generate(d)
            proc = subprocess.run([sys.executable, "-m", "l5x_linter", "check", f"{d}/demo_line.L5X",
                                   "--rules", f"{d}/rules.json"],
                                  cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(proc.returncode, 1, proc.stderr)
        lines = proc.stdout.splitlines()
        got = [re.match(r"(\S+) (\S+) +(.+?)  ", line).groups() for line in lines[:-2]]
        self.assertEqual(got, EXPECTED)
        self.assertEqual(lines[-2], "findings: 6 error, 12 warning, 2 info")
        self.assertEqual(lines[-1], "routines not analyzed: 1 (SFC)")


if __name__ == "__main__":
    unittest.main()
