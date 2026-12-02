"""Text and JSON output."""
import json

from .rules import RULES, coverage


def counts(findings):
    c = {"error": 0, "warning": 0, "info": 0}
    for f in findings:
        c[f.severity] += 1
    return c


def finding_line(f):
    return f"{f.id} {f.severity:<7}  {f.location}  {f.message}"


def check_text(findings, unanalyzed=()):
    lines = [finding_line(f) for f in findings]
    c = counts(findings)
    lines.append(f"findings: {c['error']} error, {c['warning']} warning, {c['info']} info")
    if unanalyzed:
        kinds = ", ".join(sorted({t or "untyped" for t in unanalyzed}))
        lines.append(f"routines not analyzed: {len(unanalyzed)} ({kinds})")
    return "\n".join(lines)


def check_json(path, findings):
    return json.dumps({
        "file": path,
        "findings": [{"id": f.id, "severity": f.severity, "location": f.location, "message": f.message}
                     for f in findings],
        "counts": counts(findings),
    }, indent=2)


def stats_rows(project):
    rows = []
    for p in project.programs:
        for r in p.routines:
            count, done, pct = coverage(r)
            rows.append({"location": f"{p.name}/{r.name}", "type": r.type,
                         "count": count, "commented": done, "coverage": pct})
    return rows


def stats_text(project):
    table = [("routine", "type", "count", "commented", "coverage")]
    for r in stats_rows(project):
        pct = "n/a" if r["coverage"] is None else f"{r['coverage']}%"
        table.append((r["location"], r["type"], str(r["count"]), str(r["commented"]), pct))
    widths = [max(len(row[i]) for row in table) for i in range(5)]
    return "\n".join("  ".join(cell.ljust(w) for cell, w in zip(row, widths)).rstrip() for row in table)


def stats_json(path, project):
    return json.dumps({"file": path, "routines": stats_rows(project)}, indent=2)


def rules_text():
    return "\n".join(f"{rid} {sev:<7}  {text}" for rid, sev, text in RULES)
