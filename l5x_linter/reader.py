"""Read an L5X controller export into the model. Refuse DTDs and entities."""
import os
import xml.etree.ElementTree as ET

from .model import CONTROLLER, Alarm, Line, Program, Project, Routine, Rung, Tag

MAX_BYTES = 50 * 1024 * 1024
ALARM_TYPES = {"ALARM_DIGITAL": "digital", "ALARM_ANALOG": "analog"}
ANALOG_LIMITS = ("HH", "H", "L", "LL")


class L5XError(Exception):
    """The file is not readable as an L5X controller project (rule L5X090)."""


def read(path):
    try:
        if os.path.getsize(path) > MAX_BYTES:
            raise L5XError("file is over 50 MB")
        with open(path, "rb") as f:
            data = f.read()
    except OSError as e:
        raise L5XError(f"cannot read file: {e.strerror or e}") from None
    return parse(data)


def parse(data):
    # Remove NUL bytes so the check also finds the markers in UTF-16 or UTF-32 text.
    scan = data.replace(b"\x00", b"").upper()
    if b"<!DOCTYPE" in scan or b"<!ENTITY" in scan:
        raise L5XError("DTD or entity declaration found; refused")
    try:
        root = ET.fromstring(data)
    except ET.ParseError as e:
        raise L5XError(f"bad XML: {e}") from None
    if root.tag != "RSLogix5000Content":
        raise L5XError(f"root element is {root.tag}, not RSLogix5000Content")
    if root.get("TargetType") != "Controller":
        raise L5XError("TargetType is not Controller; partial exports are out of scope")
    ctl = root.find("Controller")
    if ctl is None:
        raise L5XError("no Controller element")
    return Project(
        controller=ctl.get("Name", ""),
        data_types=[e.get("Name", "") for e in ctl.findall("DataTypes/DataType")],
        aois=[e.get("Name", "") for e in ctl.findall("AddOnInstructionDefinitions/AddOnInstructionDefinition")],
        tags=_tags(ctl, CONTROLLER),
        programs=[_program(p) for p in ctl.findall("Programs/Program")],
    )


def _text(el, path):
    child = el.find(path)
    return (child.text or "").strip() if child is not None else ""


def _int(value, default):
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _tags(parent, scope):
    out = []
    for t in parent.findall("Tags/Tag"):
        tag = Tag(
            name=t.get("Name", ""),
            scope=scope,
            tag_type=t.get("TagType", "Base"),
            data_type=t.get("DataType", ""),
            alias_for=t.get("AliasFor", ""),
            external_access=t.get("ExternalAccess", ""),
            description=_text(t, "Description"),
        )
        if tag.data_type in ALARM_TYPES:
            tag.alarm = _alarm(t, ALARM_TYPES[tag.data_type])
        out.append(tag)
    return out


def _alarm(t, kind):
    alarm = Alarm(kind)
    for data in t.findall("Data[@Format='Alarm']"):
        params = data.find(".//AlarmAnalogParameters")
        if params is not None:
            alarm.enabled_limits = {k for k in ANALOG_LIMITS if params.get(k + "Enabled", "false").lower() == "true"}
        for msg in data.iter("Message"):
            alarm.messages[msg.get("Type", "")] = _text(msg, "Text")
    return alarm


def _program(p):
    name = p.get("Name", "")
    return Program(
        name=name,
        description=_text(p, "Description"),
        routines=[_routine(r) for r in p.findall("Routines/Routine")],
        tags=_tags(p, name),
    )


def _routine(r):
    rt = Routine(r.get("Name", ""), r.get("Type", ""), _text(r, "Description"))
    if rt.type == "RLL":
        rt.rungs = [Rung(_int(n.get("Number"), i), _text(n, "Comment"), _text(n, "Text"))
                    for i, n in enumerate(r.findall("RLLContent/Rung"))]
    elif rt.type == "ST":
        rt.lines = [Line(_int(n.get("Number"), i), n.text or "")
                    for i, n in enumerate(r.findall("STContent/Line"))]
    elif rt.type == "FBD":
        rt.operands = [e.get("Operand") for c in r.findall("FBDContent")
                       for e in c.iter() if e.get("Operand") is not None]
    return rt
