import unittest

from l5x_linter import reader
from tests.helpers import g, parse


class ReaderTests(unittest.TestCase):
    def test_root_and_target_type(self):
        with self.assertRaisesRegex(reader.L5XError, "root element"):
            reader.parse(b"<Other TargetType='Controller'/>")
        with self.assertRaisesRegex(reader.L5XError, "partial exports"):
            reader.parse(b"<RSLogix5000Content TargetType='Rung'><Controller/></RSLogix5000Content>")
        with self.assertRaisesRegex(reader.L5XError, "bad XML"):
            reader.parse(b"<RSLogix5000Content")
        self.assertEqual(parse().controller, "TEST_PLC")

    def test_dtd_and_entity_rejected(self):
        with self.assertRaisesRegex(reader.L5XError, "DTD"):
            reader.parse(g.bad_dtd().encode("utf-8"))
        with self.assertRaisesRegex(reader.L5XError, "DTD"):
            reader.parse(g.bad_dtd().encode("utf-16"))

    def test_tag_attributes(self):
        p = parse(tags=[g.tag("Motor_Run", "BOOL", "Main motor run", access="Read Only"),
                        g.alias("Lamp", "Motor_Run.0", "lamp")])
        t, a = p.tags
        self.assertEqual((t.name, t.scope, t.tag_type, t.data_type, t.external_access, t.description),
                         ("Motor_Run", "controller", "Base", "BOOL", "Read Only", "Main motor run"))
        self.assertEqual((a.tag_type, a.alias_for), ("Alias", "Motor_Run.0"))

    def test_program_scope_tags(self):
        p = parse(programs=[g.program("Prog", [g.tag("Local_A", "DINT", "a")], [], "x")])
        self.assertEqual(p.programs[0].tags[0].name, "Local_A")
        self.assertEqual(p.programs[0].tags[0].scope, "Prog")
        self.assertEqual(p.programs[0].description, "x")

    def test_alarm_messages_and_limits(self):
        p = parse(tags=[g.analog_alarm("A1", {"HH", "LL"}, {"HH": "too high", "LL": "  "}, "x"),
                        g.digital_alarm("D1", "flow low", "x")])
        a, d = p.tags
        self.assertEqual(a.alarm.kind, "analog")
        self.assertEqual(a.alarm.enabled_limits, {"HH", "LL"})
        self.assertEqual(a.alarm.messages, {"HH": "too high", "LL": ""})
        self.assertEqual((d.alarm.kind, d.alarm.messages), ("digital", {"DM": "flow low"}))

    def test_rung_comment_and_text(self):
        p = parse(programs=[g.program("P", [], [g.rll("R", [("c0", "XIC(A)OTE(B);"), ("", "NOP();")], "d")])])
        r = p.programs[0].routines[0]
        self.assertEqual(r.type, "RLL")
        self.assertEqual([(x.number, x.comment, x.text) for x in r.rungs],
                         [(0, "c0", "XIC(A)OTE(B);"), (1, "", "NOP();")])

    def test_st_lines(self):
        p = parse(programs=[g.program("P", [], [g.st("S", ["// c", "A := B;"], "d")])])
        r = p.programs[0].routines[0]
        self.assertEqual([(x.number, x.text) for x in r.lines], [(0, "// c"), (1, "A := B;")])

    def test_fbd_operands(self):
        p = parse(programs=[g.program("P", [], [g.fbd("F", [("IRef", "In_A.Val"), ("Block", "Add_1"),
                                                           ("ORef", "Out_B")], "d")])])
        self.assertEqual(p.programs[0].routines[0].operands, ["In_A.Val", "Add_1", "Out_B"])


if __name__ == "__main__":
    unittest.main()
