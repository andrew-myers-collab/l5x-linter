"""Command line: check, stats, rules."""
import argparse
import sys

from . import naming, reader, report, rules
from .model import Finding

SEV_ORDER = {"info": 0, "warning": 1, "error": 2}


def build_parser():
    p = argparse.ArgumentParser(prog="l5x_linter", description="Lint an L5X controller project export.")
    sub = p.add_subparsers(dest="command", required=True)
    c = sub.add_parser("check", help="list findings")
    c.add_argument("file")
    c.add_argument("--rules", help="naming rules JSON file")
    c.add_argument("--format", choices=["text", "json"], default="text")
    c.add_argument("--min-severity", choices=list(SEV_ORDER), default="info")
    c.add_argument("--enable", action="append", default=[], metavar="RULE_ID",
                   help="turn on an off-by-default rule (L5X034)")
    s = sub.add_parser("stats", help="comment coverage per routine")
    s.add_argument("file")
    s.add_argument("--format", choices=["text", "json"], default="text")
    sub.add_parser("rules", help="print the rule table")
    return p


def _load(path, fmt):
    """Return (project, None) or (None, exit code 2 after printing L5X090)."""
    try:
        return reader.read(path), None
    except reader.L5XError as e:
        f = [Finding("L5X090", "error", path, str(e))]
        print(report.check_json(path, f) if fmt == "json" else report.check_text(f))
        return None, 2


def cmd_check(args):
    for rid in args.enable:
        if rid.upper() not in rules.SEVERITY:
            print(f"error: unknown rule ID {rid}", file=sys.stderr)
            return 2
    try:
        cfg = naming.load(args.rules)
    except naming.RulesError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    project, code = _load(args.file, args.format)
    if project is None:
        return code
    floor = SEV_ORDER[args.min_severity]
    findings = [f for f in rules.check(project, cfg, args.enable) if SEV_ORDER[f.severity] >= floor]
    if args.format == "json":
        print(report.check_json(args.file, findings))
    else:
        print(report.check_text(findings, rules.unanalyzed(project)))
    return 1 if any(f.severity in ("warning", "error") for f in findings) else 0


def cmd_stats(args):
    project, code = _load(args.file, args.format)
    if project is None:
        return code
    print(report.stats_json(args.file, project) if args.format == "json" else report.stats_text(project))
    return 0


def cmd_rules(args):
    print(report.rules_text())
    return 0


def main(argv=None):
    args = build_parser().parse_args(argv)
    return {"check": cmd_check, "stats": cmd_stats, "rules": cmd_rules}[args.command](args)
