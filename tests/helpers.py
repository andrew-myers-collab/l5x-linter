"""Small builders for inline test projects."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import gen_samples as g  # noqa: E402

from l5x_linter import naming, reader, rules  # noqa: E402


def project_xml(tags=(), programs=(), data_types=(), aois=()):
    return g.project("TEST_PLC", list(tags), list(programs), data_types, aois)


def parse(**kw):
    return reader.parse(project_xml(**kw).encode("utf-8"))


def lint(enable=(), cfg=None, **kw):
    return rules.check(parse(**kw), cfg or naming.load(), enable)


def ids(findings, rid=None):
    """(id, location) pairs, optionally for one rule only."""
    return [(f.id, f.location) for f in findings if rid is None or f.id == rid]


def used_rung(*names):
    """One commented RLL routine that references every name."""
    logic = "".join(f"XIC({n})" for n in names) + "NOP();"
    return g.rll("Main", [("uses tags", logic)], "main routine")


def prog(routines, tags=(), name="Prog", text="program"):
    return g.program(name, list(tags), list(routines), text)
