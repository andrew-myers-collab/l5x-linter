"""Lint rules. check() returns the sorted findings for one project."""
import re

from . import naming
from .model import CONTROLLER, Finding
from .refs import Scope, base_name, fbd_operands, rll_operands, st_line_commented, st_operands, st_strip

RULES = [
    ("L5X001", "warning", "tag is never referenced in logic and has no external access"),
    ("L5X002", "info", "tag is never referenced in logic but may be used outside it (HMI access, alarm, produced/consumed)"),
    ("L5X010", "warning", "name does not match the naming regex for its kind (tag, program, routine)"),
    ("L5X011", "error", "name is longer than max_length"),
    ("L5X012", "error", "two names in one scope differ only by case"),
    ("L5X020", "error", "alarm has no message text (digital DM, or an enabled analog limit)"),
    ("L5X030", "warning", "routine has no description"),
    ("L5X031", "warning", "RLL rung has no comment"),
    ("L5X032", "warning", "routine comment coverage is below min_rung_comment_pct"),
    ("L5X033", "warning", "program has no description"),
    ("L5X034", "info", "tag has no description (off by default; --enable L5X034)"),
    ("L5X040", "error", "alias target base tag does not exist in scope"),
    ("L5X041", "error", "operand in logic is not a declared tag, AOI name, or data type name"),
    ("L5X090", "error", "file is not readable as an L5X controller project"),
    ("L5X091", "info", "SFC or unknown routine type; its references are not read"),
]
SEVERITY = {rid: sev for rid, sev, _ in RULES}
DEFAULT_OFF = {"L5X034"}
ANALYZED = {"RLL", "ST", "FBD"}
ANALOG_LIMITS = ("HH", "H", "L", "LL")
EXTERNAL = {"Read/Write", "Read Only"}


def tag_location(tag):
    return tag.name if tag.scope == CONTROLLER else f"{tag.scope}/{tag.name}"


def coverage(routine):
    """Return (count, commented, pct). pct is None when the count is 0."""
    if routine.type == "RLL":
        total, done = len(routine.rungs), sum(1 for r in routine.rungs if r.comment)
    elif routine.type == "ST":
        total, done = len(routine.lines), sum(1 for ln in routine.lines if st_line_commented(ln.text))
    else:
        total = done = 0
    return total, done, (round(done * 100 / total, 1) if total else None)


def unanalyzed(project):
    """Types of the routines whose logic is not read."""
    return [r.type for p in project.programs for r in p.routines if r.type not in ANALYZED]


def _logic_refs(prog, routine):
    """Yield (location, operand names) for each rung, line, or FBD routine."""
    loc = f"{prog.name}/{routine.name}"
    if routine.type == "RLL":
        for rung in routine.rungs:
            yield f"{loc} rung {rung.number}", rll_operands(rung.text)
    elif routine.type == "ST":
        # Strip comments over the whole routine so multi-line comments go too.
        joined = "\n".join(ln.text.replace("\n", " ") for ln in routine.lines)
        for ln, text in zip(routine.lines, st_strip(joined).split("\n")):
            yield f"{loc} line {ln.number}", st_operands(text)
    elif routine.type == "FBD":
        yield loc, [n for op in routine.operands for n in fbd_operands(op)]


def _sort_key(f):
    natural = [int(p) if p.isdigit() else p.lower() for p in re.split(r"(\d+)", f.location)]
    return f.id, natural, f.location, f.message


def check(project, cfg=None, enable=()):
    cfg = cfg or naming.load()
    enabled = {e.upper() for e in enable}
    out = []

    def add(rid, loc, msg):
        out.append(Finding(rid, SEVERITY[rid], loc, msg))

    def names(kind, items):  # items: list of (name, location)
        for name, loc in items:
            for rid, msg in naming.check_name(kind, name, cfg):
                add(rid, loc, msg)
        for i, first in naming.case_duplicates([n for n, _ in items]):
            add("L5X012", items[i][1], f"name differs only by case from '{first}'")

    all_tags = list(project.tags) + [t for p in project.programs for t in p.tags]
    names("tag", [(t.name, tag_location(t)) for t in project.tags])
    names("program", [(p.name, p.name) for p in project.programs])
    for p in project.programs:
        names("routine", [(r.name, f"{p.name}/{r.name}") for r in p.routines])
        names("tag", [(t.name, tag_location(t)) for t in p.tags])

    # References: mark used tags, report unknown operands.
    known = {n.lower() for n in project.data_types + project.aois}
    used, unknown_seen = set(), set()
    for p in project.programs:
        scope = Scope(project.tags, p.tags)
        if not p.description:
            add("L5X033", p.name, "program has no description")
        for r in p.routines:
            loc = f"{p.name}/{r.name}"
            if not r.description:
                add("L5X030", loc, "routine has no description")
            if r.type not in ANALYZED:
                add("L5X091", loc, f"{r.type or 'untyped'} routine not analyzed; L5X001 results may be incomplete")
                continue
            for place, operands in _logic_refs(p, r):
                for op in operands:
                    tags = scope.expand(op)
                    used.update(id(t) for t in tags)
                    if not tags and op.lower() not in known and (loc, op.lower()) not in unknown_seen:
                        unknown_seen.add((loc, op.lower()))
                        add("L5X041", place, f"operand '{op}' is not a declared tag")
            if r.type == "RLL":
                for rung in r.rungs:
                    if not rung.comment:
                        add("L5X031", f"{loc} rung {rung.number}", "rung has no comment")
            _, _, pct = coverage(r)
            if pct is not None and pct < cfg["min_rung_comment_pct"]:
                add("L5X032", loc, f"comment coverage {pct}% is below {cfg['min_rung_comment_pct']}%")

    for t in all_tags:
        loc = tag_location(t)
        if id(t) not in used:
            if t.external_access in EXTERNAL or t.alarm is not None or t.tag_type in ("Produced", "Consumed"):
                add("L5X002", loc, "tag is not referenced in logic (external use possible)")
            else:
                add("L5X001", loc, "tag is never referenced in logic")
        if t.alarm is not None:
            if t.alarm.kind == "digital" and not t.alarm.messages.get("DM"):
                add("L5X020", loc, "digital alarm has no DM message text")
            elif t.alarm.kind == "analog":
                for lim in ANALOG_LIMITS:
                    if lim in t.alarm.enabled_limits and not t.alarm.messages.get(lim):
                        add("L5X020", f"{loc}/{lim}", f"analog limit {lim} is enabled but has no message text")
        if t.tag_type == "Alias":
            scope = Scope(project.tags, next((p.tags for p in project.programs if p.name == t.scope), ()))
            target = base_name(t.alias_for)
            if not target or not scope.find_all(target, t.scope == CONTROLLER):
                add("L5X040", loc, f"alias target '{t.alias_for}' does not exist in scope")
        if "L5X034" in enabled and not t.description:
            add("L5X034", loc, "tag has no description")

    return sorted(out, key=_sort_key)
