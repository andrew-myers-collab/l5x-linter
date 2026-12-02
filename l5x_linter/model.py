"""Dataclasses for the parts of an L5X project that the linter reads."""
from dataclasses import dataclass, field

CONTROLLER = "controller"  # scope value for controller-scope tags


@dataclass
class Alarm:
    kind: str  # "digital" or "analog"
    messages: dict = field(default_factory=dict)  # message type -> text
    enabled_limits: set = field(default_factory=set)  # analog only: HH, H, L, LL


@dataclass
class Tag:
    name: str
    scope: str = CONTROLLER  # CONTROLLER or the program name
    tag_type: str = "Base"
    data_type: str = ""
    alias_for: str = ""
    external_access: str = ""
    description: str = ""
    alarm: Alarm | None = None


@dataclass
class Rung:
    number: int
    comment: str = ""
    text: str = ""


@dataclass
class Line:
    number: int
    text: str = ""


@dataclass
class Routine:
    name: str
    type: str
    description: str = ""
    rungs: list = field(default_factory=list)  # RLL
    lines: list = field(default_factory=list)  # ST
    operands: list = field(default_factory=list)  # FBD Operand attribute values


@dataclass
class Program:
    name: str
    description: str = ""
    routines: list = field(default_factory=list)
    tags: list = field(default_factory=list)


@dataclass
class Project:
    controller: str
    data_types: list = field(default_factory=list)
    aois: list = field(default_factory=list)
    tags: list = field(default_factory=list)
    programs: list = field(default_factory=list)


@dataclass
class Finding:
    id: str
    severity: str
    location: str
    message: str
