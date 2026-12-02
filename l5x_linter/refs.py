"""Operand extraction from logic text, and tag lookup by scope."""
import re

from .model import CONTROLLER

MAX_ALIAS_DEPTH = 5

# Order matters: radix literal, then number, then identifier (with optional
# leading dot for a member and optional "(" for an instruction or function).
_TOKEN = re.compile(
    r"\d+#[0-9A-Fa-f_]+"
    r"|\d+(?:\.\d+)?(?:[eE][+-]?\d+)?"
    r"|(\.?)([A-Za-z_][A-Za-z0-9_]*)(\s*\()?"
)
_ST_STRIP = re.compile(r"\(\*.*?\*\)|/\*.*?\*/|//[^\n]*|'[^']*'|\"[^\"]*\"", re.S)
ST_KEYWORDS = frozenset(
    "IF THEN ELSIF ELSE END_IF CASE OF END_CASE FOR TO BY DO END_FOR WHILE END_WHILE "
    "REPEAT UNTIL END_REPEAT RETURN EXIT AND OR XOR NOT MOD TRUE FALSE".split()
)


def _scan(text, skip=frozenset()):
    out = []
    for m in _TOKEN.finditer(text):
        dot, name, call = m.group(1), m.group(2), m.group(3)
        if name is None or dot or call or name.upper() in skip:
            continue
        out.append(name)
    return list(dict.fromkeys(out))


def base_name(operand):
    """Return the text before the first '.' or '['."""
    return re.split(r"[.\[]", operand, maxsplit=1)[0].strip()


def rll_operands(text):
    """Base tag names in one rung of ladder text."""
    return _scan(text)


def st_strip(text):
    """Replace ST comments and string literals with blanks; keep line breaks."""
    return _ST_STRIP.sub(lambda m: "\n" * m.group().count("\n") or " ", text)


def st_operands(text):
    """Base tag names in structured text."""
    return _scan(st_strip(text), ST_KEYWORDS)


def st_line_commented(text):
    return any(mark in text for mark in ("//", "(*", "*)", "/*", "*/"))


def fbd_operands(operand):
    """Base tag names in one FBD Operand attribute value."""
    return _scan(operand)


class Scope:
    """Tag lookup for one program: program tags shadow controller tags."""

    def __init__(self, controller_tags, program_tags=()):
        self.ctl = self._index(controller_tags)
        self.prog = self._index(program_tags)

    @staticmethod
    def _index(tags):
        index = {}
        for t in tags:
            index.setdefault(t.name.lower(), []).append(t)
        return index

    def find_all(self, name, controller_only=False):
        key = name.lower()
        if not controller_only and key in self.prog:
            return self.prog[key]
        return self.ctl.get(key, [])

    def expand(self, name):
        """Tags for name plus alias targets, up to MAX_ALIAS_DEPTH levels."""
        out = []
        todo = [(t, 0) for t in self.find_all(name)]
        while todo:
            tag, depth = todo.pop()
            if any(t is tag for t in out):
                continue
            out.append(tag)
            if tag.tag_type == "Alias" and tag.alias_for and depth < MAX_ALIAS_DEPTH:
                targets = self.find_all(base_name(tag.alias_for), tag.scope == CONTROLLER)
                todo += [(t, depth + 1) for t in targets]
        return out
