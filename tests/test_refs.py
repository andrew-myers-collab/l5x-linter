import unittest

from l5x_linter.model import Tag
from l5x_linter.refs import Scope, base_name, fbd_operands, rll_operands, st_operands


class RefsTests(unittest.TestCase):
    def test_mnemonic_skipped(self):
        self.assertEqual(rll_operands("XIC(Start_PB)OTE(Motor_Run);"), ["Start_PB", "Motor_Run"])

    def test_member_and_array_base(self):
        self.assertEqual(rll_operands("XIC(Timer_1.DN)OTE(Words[3].5);"), ["Timer_1", "Words"])
        self.assertEqual(base_name("Words[3].5"), "Words")
        self.assertEqual(fbd_operands("Pid_1.PV"), ["Pid_1"])

    def test_index_operands(self):
        self.assertEqual(rll_operands("MOV(Src[Idx],Dst[Row.Col]);"), ["Src", "Idx", "Dst", "Row"])

    def test_radix_literals(self):
        self.assertEqual(rll_operands("MOV(16#FF,A)MOV(2#1010,B)MOV(8#17,C)MOV(1.5e3,D);"),
                         ["A", "B", "C", "D"])

    def test_question_mark_skipped(self):
        self.assertEqual(rll_operands("TON(T1,?,?);"), ["T1"])

    def test_st_keywords_skipped(self):
        text = "IF a AND NOT b THEN c := TRUE; elsif d then e := false; END_IF;"
        self.assertEqual(st_operands(text), ["a", "b", "c", "d", "e"])

    def test_st_comments_removed(self):
        text = "A := B; // Cx\n(* Dx\n Ex *) F := G; /* Hx */"
        self.assertEqual(st_operands(text), ["A", "B", "F", "G"])

    def test_st_strings_removed(self):
        self.assertEqual(st_operands("Msg := 'Hello World'; Txt := \"Other Text\"; X := LEN(Msg);"),
                         ["Msg", "Txt", "X"])

    def test_case_insensitive_match(self):
        tag = Tag("Motor_Run")
        self.assertEqual(Scope([tag]).expand("MOTOR_RUN"), [tag])
        self.assertEqual(Scope([tag]).expand("Other"), [])

    def test_alias_chain_of_two(self):
        c = Tag("Base_Bit")
        b = Tag("Mid", tag_type="Alias", alias_for="Base_Bit")
        a = Tag("Top", tag_type="Alias", alias_for="mid.0")
        found = Scope([a, b, c]).expand("Top")
        self.assertEqual({t.name for t in found}, {"Top", "Mid", "Base_Bit"})


if __name__ == "__main__":
    unittest.main()
