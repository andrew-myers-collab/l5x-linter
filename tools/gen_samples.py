"""Write the synthetic sample files. Deterministic: the same bytes on every run.

Usage: python tools/gen_samples.py [OUTDIR]   (default: samples/)
"""
import json
import sys
from pathlib import Path

LONG_TAG = "Conveyor_Infeed_Photo_Eye_Block_Delay_Tmr"  # 41 characters
assert len(LONG_TAG) == 41


def cdata(text):
    return f"<![CDATA[{text}]]>"


def desc(text):
    return f"<Description>{cdata(text)}</Description>\n" if text else ""


def tag(name, data_type="BOOL", text="", access="Read/Write", tag_type="Base", alias_for="", body=""):
    attrs = f'Name="{name}" TagType="{tag_type}"'
    attrs += f' AliasFor="{alias_for}"' if alias_for else f' DataType="{data_type}"'
    if access:
        attrs += f' ExternalAccess="{access}"'
    return f"<Tag {attrs}>\n{desc(text)}{body}</Tag>\n"


def alias(name, target, text):
    return tag(name, text=text, tag_type="Alias", alias_for=target)


def messages(texts):
    items = "".join(f'<Message Type="{k}"><Text>{cdata(v)}</Text></Message>' for k, v in texts.items())
    return f"<AlarmConfig><Messages>{items}</Messages></AlarmConfig>\n"


def digital_alarm(name, dm_text, text):
    body = ('<Data Format="Alarm">\n<AlarmDigitalParameters Severity="500" />\n'
            f"{messages({'DM': dm_text})}</Data>\n")
    return tag(name, "ALARM_DIGITAL", text, body=body)


def analog_alarm(name, enabled, texts, text):
    flags = " ".join(f'{k}Enabled="{"true" if k in enabled else "false"}"' for k in ("HH", "H", "L", "LL"))
    body = f'<Data Format="Alarm">\n<AlarmAnalogParameters {flags} />\n{messages(texts)}</Data>\n'
    return tag(name, "ALARM_ANALOG", text, body=body)


def rll(name, rungs, text=""):
    out = [f'<Routine Name="{name}" Type="RLL">\n', desc(text), "<RLLContent>\n"]
    for i, (comment, logic) in enumerate(rungs):
        out.append(f'<Rung Number="{i}" Type="N">\n')
        if comment:
            out.append(f"<Comment>{cdata(comment)}</Comment>\n")
        out.append(f"<Text>{cdata(logic)}</Text>\n</Rung>\n")
    out.append("</RLLContent>\n</Routine>\n")
    return "".join(out)


def st(name, lines, text=""):
    body = "".join(f'<Line Number="{i}">{cdata(ln)}</Line>\n' for i, ln in enumerate(lines))
    return f'<Routine Name="{name}" Type="ST">\n{desc(text)}<STContent>\n{body}</STContent>\n</Routine>\n'


def fbd(name, refs, text=""):
    body = "".join(f'<{kind} ID="{i}" X="{100 + 200 * i}" Y="100" Operand="{op}" />\n'
                   for i, (kind, op) in enumerate(refs))
    return (f'<Routine Name="{name}" Type="FBD">\n{desc(text)}<FBDContent SheetSize="Letter">\n'
            f'<Sheet Number="1">\n{body}</Sheet>\n</FBDContent>\n</Routine>\n')


def sfc(name, text=""):
    return (f'<Routine Name="{name}" Type="SFC">\n{desc(text)}<SFCContent SheetSize="Letter">\n'
            '<Step ID="0" X="100" Y="100" Operand="Step_000" InitialStep="true" />\n</SFCContent>\n</Routine>\n')


def program(name, tags, routines, text=""):
    return (f'<Program Name="{name}" MainRoutineName="{name}_Main" Type="Normal">\n{desc(text)}'
            f'<Tags>\n{"".join(tags)}</Tags>\n<Routines>\n{"".join(routines)}</Routines>\n</Program>\n')


def project(controller, tags, programs, data_types=(), aois=()):
    dts = "".join(f'<DataType Name="{n}" Family="NoFamily" Class="User" />\n' for n in data_types)
    aoi = "".join(f'<AddOnInstructionDefinition Name="{n}" />\n' for n in aois)
    return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
            '<RSLogix5000Content SchemaRevision="1.0" SoftwareRevision="1.00" '
            f'TargetName="{controller}" TargetType="Controller" ContainsContext="false">\n'
            f'<Controller Use="Target" Name="{controller}" ProcessorType="DEMO-CPU">\n'
            f"<DataTypes>\n{dts}</DataTypes>\n"
            f"<AddOnInstructionDefinitions>\n{aoi}</AddOnInstructionDefinitions>\n"
            f'<Tags>\n{"".join(tags)}</Tags>\n<Programs>\n{"".join(programs)}</Programs>\n'
            "</Controller>\n</RSLogix5000Content>\n")


def demo_line():
    tags = [
        tag("Start_PB", text="Start push button"),
        tag("Stop_PB", text="Stop push button"),
        tag("Motor_Run", text="Main motor run"),
        alias("Run_Lamp", "Motor_Run", "Run lamp, alias of Motor_Run"),
        alias("Bad_Alias", "Missing_Tag", "Alias to a tag that does not exist"),
        tag("Spare_Bool", text="Spare bit, not used", access="None"),
        tag("HMI_Setpoint", "REAL", "Setpoint written by the HMI"),
        tag("tank_temp", "REAL", "Tank temperature"),
        tag("Motor__Speed", "REAL", "Motor speed"),
        tag(LONG_TAG, "TIMER", "Infeed photo eye delay timer"),
        tag("Line_Speed", "REAL", "Line speed"),
        tag("LINE_SPEED", "REAL", "Line speed copy"),
        tag("Tank_Level", "REAL", "Tank level raw"),
        tag("Conv_Fwd", text="Conveyor forward"),
        tag("Conv_Mask", "DINT[2]", "Conveyor mask words"),
        tag("Blend_Out", "REAL", "Blend output"),
        digital_alarm("Low_Flow_Alm", "", "Low flow alarm"),
        analog_alarm("Tank_Level_Alm", {"HH", "H"}, {"HH": "Tank level high high", "H": ""}, "Tank level alarm"),
        digital_alarm("Hi_Press_Alm", "Pressure high", "High pressure alarm"),
    ]
    main_rungs = [
        ("Start/stop seal-in through the run lamp alias", "[XIC(Start_PB),XIC(Run_Lamp)]XIO(Stop_PB)OTE(Run_Lamp);"),
        ("Drive the conveyor forward when running", "XIC(Run_Lamp)OTE(Conv_Fwd);"),
        ("", "[XIC(Low_Flow_Alm.InAlarm),XIC(Hi_Press_Alm.InAlarm)]OTU(Run_Lamp);"),
        ("Tank level alarm stops the motor", "XIC(Tank_Level_Alm.InAlarm)OTU(Run_Lamp);"),
        ("Copy line speed", "MOV(Line_Speed,LINE_SPEED);"),
        ("", "MUL(Motor__Speed,2.5,tank_temp);"),
    ]
    conveyor_rungs = [
        ("Infeed delay timer", f"XIC(Run_Lamp)TON({LONG_TAG},?,?);"),
        ("", f"XIC({LONG_TAG}.DN)OTL(Conv_Fwd);"),
        ("", "XIC(Ghost_Tag)OTE(Bad_Alias);"),
        ("", "MOV(16#00FF,Conv_Mask[Step_Index]);"),
    ]
    calc_lines = [
        "// Scale the tank level to percent",
        "Tank_Level_Pct := Tank_Level / 10.0; (* raw 0-1000 *)",
        "IF Tank_Level_Pct > 90.0 THEN",
        "    Step_Index := 1; // high level step",
        "END_IF;",
    ]
    main = program("MainProgram", [
        tag("Step_Index", "DINT", "Sequence step index"),
        tag("Tank_Level_Pct", "REAL", "Tank level in percent"),
    ], [
        rll("MainRoutine", main_rungs, "Motor start/stop and alarms"),
        rll("Conveyor", conveyor_rungs),
        st("Calc", calc_lines, "Tank level scaling"),
        fbd("Blend", [("IRef", "Tank_Level"), ("ORef", "Blend_Out")], "Blend output"),
        sfc("Sequence", "Fill sequence"),
    ], "Main line logic")
    packaging = program("Packaging", [
        tag("Local_Count", "DINT", "Spare counter, not used", access="None"),
        tag("Pack_Run", text="Packer run"),
    ], [
        rll("Pack_Main", [("Run the packer with the conveyor", "XIC(Conv_Fwd)OTE(Pack_Run);")], "Packer control"),
    ])
    return project("DEMO_PLC1", tags, [main, packaging], ["Recipe_Type"], ["Valve_Ctl"])


def clean():
    tags = [
        tag("Start_PB", text="Start push button"),
        tag("Stop_PB", text="Stop push button"),
        tag("Motor_Run", text="Main motor run"),
        alias("Run_Lamp", "Motor_Run", "Run lamp, alias of Motor_Run"),
        tag("Tank_Level", "REAL", "Tank level raw"),
        tag("Flow_Rate", "REAL", "Flow rate"),
        tag("Valve_Cmd", "REAL", "Valve command"),
        digital_alarm("Low_Flow_Alm", "Flow low", "Low flow alarm"),
        analog_alarm("Tank_Level_Alm", {"HH", "L"}, {"HH": "Tank level high high", "L": "Tank level low"},
                     "Tank level alarm"),
    ]
    rungs = [
        ("Start/stop seal-in through the run lamp alias", "[XIC(Start_PB),XIC(Run_Lamp)]XIO(Stop_PB)OTE(Run_Lamp);"),
        ("Stop on alarms", "[XIC(Low_Flow_Alm.InAlarm),XIC(Tank_Level_Alm.InAlarm)]OTU(Run_Lamp);"),
        ("Copy flow rate to the valve", "MOV(Flow_Rate,Valve_Cmd);"),
    ]
    main = program("MainProgram", [tag("Level_Pct", "REAL", "Tank level in percent")], [
        rll("MainRoutine", rungs, "Motor start/stop"),
        st("Calc", ["// Scale the tank level", "Level_Pct := Tank_Level / 10.0; // percent"], "Level scaling"),
        fbd("Blend", [("IRef", "Flow_Rate"), ("ORef", "Valve_Cmd")], "Valve blend"),
    ], "Main line logic")
    return project("CLEAN_PLC1", tags, [main])


def bad_dtd():
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<!DOCTYPE RSLogix5000Content [<!ENTITY demo "DEMO">]>\n'
            '<RSLogix5000Content TargetType="Controller">\n'
            '<Controller Name="&demo;" />\n</RSLogix5000Content>\n')


RULES_JSON = {
    "tag": "^[A-Z][A-Za-z0-9]*(_[A-Z0-9][A-Za-z0-9]*)*$",
    "program": "^[A-Z][A-Za-z0-9]*(_[A-Z0-9][A-Za-z0-9]*)*$",
    "routine": "^[A-Z][A-Za-z0-9]*(_[A-Z0-9][A-Za-z0-9]*)*$",
    "max_length": 40,
    "min_rung_comment_pct": 50,
}


def main(argv):
    out = Path(argv[1]) if len(argv) > 1 else Path(__file__).resolve().parent.parent / "samples"
    out.mkdir(parents=True, exist_ok=True)
    files = {
        "demo_line.L5X": demo_line(),
        "clean.L5X": clean(),
        "bad_dtd.L5X": bad_dtd(),
        "rules.json": json.dumps(RULES_JSON, indent=2) + "\n",
    }
    for name, text in files.items():
        with open(out / name, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
    print(f"wrote {len(files)} files to {out}")


if __name__ == "__main__":
    main(sys.argv)
