"""Naming rules: load the JSON rules file and check names."""
import json
import re

DEFAULT_REGEX = r"^[A-Z][A-Za-z0-9]*(_[A-Z0-9][A-Za-z0-9]*)*$"
KINDS = ("tag", "program", "routine")
DEFAULTS = {
    "tag": DEFAULT_REGEX,
    "program": DEFAULT_REGEX,
    "routine": DEFAULT_REGEX,
    "max_length": 40,
    "min_rung_comment_pct": 50,
}


class RulesError(Exception):
    """The rules file is not usable."""


def load(path=None):
    cfg = dict(DEFAULTS)
    if path:
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, ValueError) as e:
            raise RulesError(f"cannot read rules file {path}: {e}") from None
        if not isinstance(data, dict):
            raise RulesError("rules file must hold a JSON object")
        cfg.update({k: v for k, v in data.items() if k in DEFAULTS})
    try:
        cfg["patterns"] = {k: re.compile(cfg[k]) for k in KINDS}
    except (re.error, TypeError) as e:
        raise RulesError(f"bad naming regex: {e}") from None
    if not isinstance(cfg["max_length"], int) or isinstance(cfg["max_length"], bool):
        raise RulesError("max_length must be an integer")
    if not isinstance(cfg["min_rung_comment_pct"], (int, float)) or isinstance(cfg["min_rung_comment_pct"], bool):
        raise RulesError("min_rung_comment_pct must be a number")
    return cfg


def check_name(kind, name, cfg):
    """Return (rule_id, message) pairs for one name."""
    out = []
    if not cfg["patterns"][kind].fullmatch(name):
        out.append(("L5X010", f"name does not match the {kind} naming rule"))
    if len(name) > cfg["max_length"]:
        out.append(("L5X011", f"name has {len(name)} characters; limit is {cfg['max_length']}"))
    return out


def case_duplicates(names):
    """Return (index, first_name) for each name that differs only by case from an earlier one."""
    seen, out = {}, []
    for i, name in enumerate(names):
        first = seen.setdefault(name.lower(), name)
        if first != name:
            out.append((i, first))
    return out
