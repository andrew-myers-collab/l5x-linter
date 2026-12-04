# l5x-linter

[![ci](https://github.com/andrew-myers-collab/l5x-linter/actions/workflows/ci.yml/badge.svg)](https://github.com/andrew-myers-collab/l5x-linter/actions/workflows/ci.yml)

## Problem
A PLC project export can hold tags that nothing uses, names that break the site rules, alarms with no operator text, and logic with no comments. Usually nobody sees these until a code review or a fault on the floor. `l5x-linter` reads an L5X (XML) controller project export, builds a model of its tags, programs, routines, rungs, and alarms, and reports each finding with a rule ID, a location, and a severity. It is a static checker for the rules listed below only. It does not prove that logic is correct and does not claim conformance to any standard.

## Quick start
Python 3.10 or later, standard library only.

```
python tools/gen_samples.py
python -m l5x_linter check samples/demo_line.L5X --rules samples/rules.json
```

Other commands:

```
python -m l5x_linter check FILE.L5X [--rules RULES.json] [--format text|json] [--min-severity info|warning|error] [--enable L5X034]
python -m l5x_linter stats FILE.L5X [--format text|json]
python -m l5x_linter rules
python -m unittest discover -s tests -t .
```

Exit codes for `check`: 0 = no warning or error; 1 = at least one warning or error; 2 = usage error or file not readable as L5X (L5X090). `stats` gives 0, or 2 on L5X090. `rules` gives 0.

## What the tool reads
All other elements and attributes are ignored.

- Root `RSLogix5000Content`, attributes `SchemaRevision`, `SoftwareRevision`, `TargetType`, `ContainsContext`. `TargetType` must be `Controller`; else L5X090 (partial exports are out of scope).
- `Controller@Name`; `Controller/DataTypes/DataType@Name` (names only); `Controller/AddOnInstructionDefinitions/AddOnInstructionDefinition@Name` (names only).
- `Controller/Tags/Tag` and `Program/Tags/Tag`: attributes `Name`, `TagType` (`Base|Alias|Produced|Consumed`), `DataType`, `AliasFor`, `ExternalAccess` (`Read/Write|Read Only|None`); child `Description`.
- Alarms: a `Tag` with `DataType="ALARM_DIGITAL"` or `"ALARM_ANALOG"`; child `Data[@Format="Alarm"]`; under it `AlarmDigitalParameters` or `AlarmAnalogParameters` (`HHEnabled`, `HEnabled`, `LEnabled`, `LLEnabled`) and `AlarmConfig/Messages/Message@Type` (`DM` digital; `HH|H|L|LL` analog) with child `Text`. Empty or blank text counts as missing.
- `Controller/Programs/Program@Name`, child `Description`, `Routines/Routine@Name@Type` (`RLL|ST|FBD|SFC`), child `Description`.
- RLL: `RLLContent/Rung@Number`, children `Comment` and `Text` (for example `XIC(Start_PB)OTE(Motor_Run);`).
- ST: `STContent/Line@Number`. A line is commented if it holds `//`, `(* *)`, or `/* */` text.
- FBD: any element under `FBDContent` with an `Operand` attribute (`IRef`, `ORef`, `Block`).

A file that holds `<!DOCTYPE` or `<!ENTITY`, or is over 50 MB, is refused (L5X090).

## Rule table

| ID | Severity | Rule |
|---|---|---|
| L5X001 | warning | Tag never referenced in any routine of its scope, and `ExternalAccess` is `None` or absent. |
| L5X002 | info | As L5X001, but `ExternalAccess` is `Read/Write` or `Read Only`, or the tag is an alarm, `Produced`, or `Consumed` (something outside the logic may use it). |
| L5X010 | warning | Name does not match the regex for its kind (tag, program, routine). |
| L5X011 | error | Name is longer than `max_length` (default 40). |
| L5X012 | error | Two names in one scope differ only by case. |
| L5X020 | error | ALARM_DIGITAL with no `DM` text; ALARM_ANALOG with an enabled limit and no text for it (location `Tag/HH`). |
| L5X030 | warning | Routine has no description. |
| L5X031 | warning | RLL rung has no comment. |
| L5X032 | warning | Routine comment coverage is below `min_rung_comment_pct` (default 50). |
| L5X033 | warning | Program has no description. |
| L5X034 | info | Tag has no description. Off by default; turn on with `--enable L5X034`. |
| L5X040 | error | Alias whose `AliasFor` base tag does not exist in scope. |
| L5X041 | error | Operand in logic that is not a declared tag in scope, an AOI name, or a data type name. |
| L5X090 | error | Not readable as an L5X controller project (bad XML, DTD present, wrong root, wrong `TargetType`, over 50 MB). Exit 2. |
| L5X091 | info | Routine of type SFC or an unknown type; its references are not read, so L5X001 results may be incomplete. |

Coverage % = commented rungs (or commented ST lines) / all rungs (or lines) x 100, rounded to one decimal place. A routine with 0 rungs or lines shows `n/a` and never fires L5X032.

Naming rules file (JSON). Missing keys use these defaults:

```json
{"tag": "^[A-Z][A-Za-z0-9]*(_[A-Z0-9][A-Za-z0-9]*)*$",
 "program": "^[A-Z][A-Za-z0-9]*(_[A-Z0-9][A-Za-z0-9]*)*$",
 "routine": "^[A-Z][A-Za-z0-9]*(_[A-Z0-9][A-Za-z0-9]*)*$",
 "max_length": 40, "min_rung_comment_pct": 50}
```

## Sample output
`python -m l5x_linter check samples/demo_line.L5X --rules samples/rules.json` (exit code 1). This is the exact list of findings planted in the demo file; `tests/test_samples.py` checks it.

```
L5X001 warning  Packaging/Local_Count  tag is never referenced in logic
L5X001 warning  Spare_Bool  tag is never referenced in logic
L5X002 info     HMI_Setpoint  tag is not referenced in logic (external use possible)
L5X010 warning  Motor__Speed  name does not match the tag naming rule
L5X010 warning  tank_temp  name does not match the tag naming rule
L5X011 error    Conveyor_Infeed_Photo_Eye_Block_Delay_Tmr  name has 41 characters; limit is 40
L5X012 error    LINE_SPEED  name differs only by case from 'Line_Speed'
L5X020 error    Low_Flow_Alm  digital alarm has no DM message text
L5X020 error    Tank_Level_Alm/H  analog limit H is enabled but has no message text
L5X030 warning  MainProgram/Conveyor  routine has no description
L5X031 warning  MainProgram/Conveyor rung 1  rung has no comment
L5X031 warning  MainProgram/Conveyor rung 2  rung has no comment
L5X031 warning  MainProgram/Conveyor rung 3  rung has no comment
L5X031 warning  MainProgram/MainRoutine rung 2  rung has no comment
L5X031 warning  MainProgram/MainRoutine rung 5  rung has no comment
L5X032 warning  MainProgram/Conveyor  comment coverage 25.0% is below 50%
L5X033 warning  Packaging  program has no description
L5X040 error    Bad_Alias  alias target 'Missing_Tag' does not exist in scope
L5X041 error    MainProgram/Conveyor rung 2  operand 'Ghost_Tag' is not a declared tag
L5X091 info     MainProgram/Sequence  SFC routine not analyzed; L5X001 results may be incomplete
findings: 6 error, 12 warning, 2 info
routines not analyzed: 1 (SFC)
```

`python -m l5x_linter stats samples/demo_line.L5X`:

```
routine                  type  count  commented  coverage
MainProgram/MainRoutine  RLL   6      4          66.7%
MainProgram/Conveyor     RLL   4      1          25.0%
MainProgram/Calc         ST    5      3          60.0%
MainProgram/Blend        FBD   0      0          n/a
MainProgram/Sequence     SFC   0      0          n/a
Packaging/Pack_Main      RLL   1      1          100.0%
```

`samples/clean.L5X` gives no findings and exit 0. `samples/bad_dtd.L5X` gives L5X090 and exit 2.

## Design notes
- **Operand extraction** (`refs.py`). A small tokenizer finds identifiers, numbers, and radix literals (`16#FF`, `2#1010`, `8#17`). An identifier directly before `(` is an instruction or function, not an operand. An identifier after `.` is a member, so the base tag is the text before the first `.` or `[`. Identifiers inside `[...]` are operands too. `?` is skipped. For ST, comments and string literals are removed first (over the whole routine, so multi-line comments go too) and the IEC 61131-3 keyword list is skipped, case-insensitive.
- **Scope**. Names compare case-insensitively. A program tag shadows a controller tag of the same name inside that program. Controller tags count as used when any program uses them; program tags only when their own program uses them.
- **Aliases**. A reference to an alias also marks its target base tag as used. Chains are followed up to 5 levels. A controller alias resolves its target in controller scope only.
- **Why XML only**. L5X is structured, so the standard library XML parser gives a reliable model. L5K text exports would need a second parser for the same data. The parser runs with no DTD or entity support: any `<!DOCTYPE` or `<!ENTITY` makes the tool refuse the file, which blocks entity-expansion attacks.
- Findings sort by rule ID, then by location (numbers in natural order).

## Limits
- SFC routines and unknown routine types are counted (L5X091) but not read. A tag used only there shows as unused.
- Add-on instruction internals are not linted. AOI names are only accepted as operands.
- HMI, SCADA, and other external use is not visible. That is why tags with external access go to L5X002 (info) instead of L5X001.
- Partial exports (`TargetType` other than `Controller`) and L5K files are refused.
- Operands that are not tags are reported by L5X041 as the rule defines it. This includes a routine name used as a `JSR` operand, I/O module paths such as `Local:1:I.Data`, and ST time literals such as `T#5s`.
- The tool does not check instruction semantics, rung logic, or the vendor XSD. It does not write or change L5X files and does not connect to a controller or vendor software.

All data is synthetic. L5X is a vendor export format; this project is not affiliated with any vendor.

## License

MIT. See [LICENSE](LICENSE).
