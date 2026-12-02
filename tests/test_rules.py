import unittest

from tests.helpers import g, ids, lint, prog, used_rung


class RulesTests(unittest.TestCase):
    def test_l5x001_unused_no_access(self):
        f = lint(tags=[g.tag("Spare", text="x", access="None"), g.tag("Used_A", text="x", access="None")],
                 programs=[prog([used_rung("Used_A")])])
        self.assertEqual(ids(f, "L5X001"), [("L5X001", "Spare")])
        quiet = lint(tags=[g.tag("Used_A", text="x", access="")], programs=[prog([used_rung("Used_A")])])
        self.assertEqual(ids(quiet), [])

    def test_l5x002_external_alarm_produced(self):
        f = lint(tags=[g.tag("Hmi_A", text="x"), g.tag("Prod_A", text="x", tag_type="Produced", access="None"),
                       g.digital_alarm("Alm_A", "text", "x")],
                 programs=[prog([used_rung()])])
        self.assertEqual(ids(f), [("L5X002", "Alm_A"), ("L5X002", "Hmi_A"), ("L5X002", "Prod_A")])
        quiet = lint(tags=[g.tag("Hmi_A", text="x")], programs=[prog([used_rung("Hmi_A")])])
        self.assertEqual(ids(quiet), [])

    def test_l5x010_naming_regex(self):
        f = lint(tags=[g.tag("bad_name", text="x"), g.tag("Good_Name", text="x")],
                 programs=[prog([used_rung("bad_name", "Good_Name")], name="lower_prog")])
        self.assertEqual(ids(f), [("L5X010", "bad_name"), ("L5X010", "lower_prog")])

    def test_l5x011_max_length(self):
        long_name = "A" * 41
        f = lint(tags=[g.tag(long_name, text="x"), g.tag("B" * 40, text="x")],
                 programs=[prog([used_rung(long_name, "B" * 40)])])
        self.assertEqual(ids(f), [("L5X011", long_name)])

    def test_l5x012_case_duplicates(self):
        f = lint(tags=[g.tag("Line_Speed", text="x"), g.tag("LINE_SPEED", text="x")],
                 programs=[prog([used_rung("Line_Speed")])])
        self.assertEqual(ids(f), [("L5X012", "LINE_SPEED")])
        # The same name in program scope shadows; it is not a duplicate.
        quiet = lint(tags=[g.tag("Speed", text="x")],
                     programs=[prog([used_rung("Speed")], tags=[g.tag("SPEED", text="x")])])
        self.assertEqual(ids(quiet, "L5X012"), [])

    def test_l5x020_digital(self):
        f = lint(tags=[g.digital_alarm("Alm_A", "  ", "x"), g.digital_alarm("Alm_B", "ok", "x")],
                 programs=[prog([used_rung("Alm_A", "Alm_B")])])
        self.assertEqual(ids(f), [("L5X020", "Alm_A")])

    def test_l5x020_analog(self):
        f = lint(tags=[g.analog_alarm("Lvl", {"HH", "H", "L"}, {"HH": "x", "LL": ""}, "x")],
                 programs=[prog([used_rung("Lvl")])])
        self.assertEqual(ids(f), [("L5X020", "Lvl/H"), ("L5X020", "Lvl/L")])
        quiet = lint(tags=[g.analog_alarm("Lvl", {"HH"}, {"HH": "x"}, "x")], programs=[prog([used_rung("Lvl")])])
        self.assertEqual(ids(quiet), [])

    def test_l5x030_routine_description(self):
        f = lint(programs=[prog([g.rll("No_Desc", [("c", "NOP();")]), g.rll("Has_Desc", [("c", "NOP();")], "d")])])
        self.assertEqual(ids(f), [("L5X030", "Prog/No_Desc")])

    def test_l5x031_rung_comment(self):
        f = lint(programs=[prog([g.rll("R", [("c", "NOP();"), ("", "NOP();"), ("c", "NOP();")], "d")])])
        self.assertEqual(ids(f), [("L5X031", "Prog/R rung 1")])

    def test_l5x032_coverage(self):
        low = g.rll("Low", [("c", "NOP();"), ("", "NOP();"), ("", "NOP();")], "d")
        half = g.rll("Half", [("c", "NOP();"), ("", "NOP();")], "d")
        empty = g.rll("Empty", [], "d")
        st_low = g.st("St_Low", ["A := 1;", "B := 2;", "C := 3; // c"], "d")
        f = lint(tags=[g.tag(n, text="x") for n in "ABC"], programs=[prog([low, half, empty, st_low])])
        self.assertEqual(ids(f, "L5X032"), [("L5X032", "Prog/Low"), ("L5X032", "Prog/St_Low")])

    def test_l5x033_program_description(self):
        f = lint(programs=[prog([used_rung()], name="No_Desc", text=""), prog([used_rung()], name="Has_Desc")])
        self.assertEqual(ids(f), [("L5X033", "No_Desc")])

    def test_l5x034_only_with_enable(self):
        kw = dict(tags=[g.tag("No_Text"), g.tag("Has_Text", text="x")],
                  programs=[prog([used_rung("No_Text", "Has_Text")])])
        self.assertEqual(ids(lint(**kw)), [])
        self.assertEqual(ids(lint(enable=["L5X034"], **kw)), [("L5X034", "No_Text")])

    def test_l5x040_alias_target_missing(self):
        f = lint(tags=[g.tag("Real_Bit", text="x"), g.alias("Good", "Real_Bit.0", "x"), g.alias("Bad", "Nope", "x")],
                 programs=[prog([used_rung("Good", "Bad")])])
        self.assertEqual(ids(f), [("L5X040", "Bad")])

    def test_l5x041_unknown_operand(self):
        f = lint(tags=[g.tag("Known", text="x")], data_types=["My_Type"], aois=["My_Aoi"],
                 programs=[prog([used_rung("Known", "Ghost", "My_Type", "My_Aoi"),
                                 g.st("S", ["Known := Ghost2; // c"], "d"),
                                 g.fbd("F", [("IRef", "Ghost3.Val")], "d")])])
        self.assertEqual(ids(f), [("L5X041", "Prog/F"), ("L5X041", "Prog/Main rung 0"),
                                  ("L5X041", "Prog/S line 0")])

    def test_l5x091_sfc_not_analyzed(self):
        f = lint(tags=[g.tag("Used_A", text="x")],
                 programs=[prog([g.sfc("Seq", "d"), g.rll("Weird", [("c", "XIC(Used_A);")], "d")
                                 .replace('Type="RLL"', 'Type="XYZ"'), used_rung("Used_A")])])
        self.assertEqual(ids(f), [("L5X091", "Prog/Seq"), ("L5X091", "Prog/Weird")])

    def test_scope_shadowing(self):
        # Program tag Speed shadows controller tag Speed, so the controller tag is unused.
        f = lint(tags=[g.tag("Speed", text="x", access="None")],
                 programs=[prog([used_rung("speed")], tags=[g.tag("Speed", text="x", access="None")])])
        self.assertEqual(ids(f), [("L5X001", "Speed")])
        # A program tag is not visible in another program.
        f = lint(programs=[prog([used_rung()], tags=[g.tag("Own", text="x", access="None")], name="P1"),
                           prog([used_rung("Own")], name="P2")])
        self.assertEqual(ids(f), [("L5X001", "P1/Own"), ("L5X041", "P2/Main rung 0")])


if __name__ == "__main__":
    unittest.main()
