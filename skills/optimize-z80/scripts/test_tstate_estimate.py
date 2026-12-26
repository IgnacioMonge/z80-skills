import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tstate_estimate import clean, clean_many, estimate

MODULE = Path(__file__).with_name("tstate_estimate.py")

class TstateEstimateTest(unittest.TestCase):
    def test_shadow_af_suffix_preserves_colon_statements_and_literals(self):
        for source in ("ex af,af': exx", "EX AF, AF' : EXX", "label: ex af,af': exx"):
            with self.subTest(source=source):
                parsed = clean_many(source)
                self.assertEqual(len(parsed), 2)
                self.assertEqual(sum(estimate(*stmt) for stmt in parsed), 8)
        for literal in ("'a:b'", "\"a:b\"", "\"a\\\":b\"", "'af'", "\"'\""):
            with self.subTest(literal=literal):
                self.assertEqual(
                    clean_many(f"ld a,{literal}: ex af,af': exx"),
                    [("ld", f"a,{literal}"), ("ex", "af,af'"), ("exx", "")],
                )
        result = self.run_audit("ex af,af': exx\n")
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("estimated_static_tstates_single_pass: 8", result.stdout)
        self.assertIn("estimated_instructions: 2 unknown_ops: 0", result.stdout)

    def test_internal_operand_spacing_preserves_timings_and_expressions(self):
        cases = {
            "ld a,( hl )": 7,
            "inc ( ix + 1 )": 23,
            "ex ( sp ),hl": 19,
            "ld a,( bc )": 7,
            "jp ( iy )": 8,
            "bit 0,( hl )": 12,
            "sll ( iy - offset ),b": 23,
            "out ( c ),0": 12,
            "ld ixh,limit - 1": 11,
            "ld a,( table + offset )": 13,
        }
        for source, expected in cases.items():
            with self.subTest(source=source):
                self.assertEqual(estimate(*clean(source)), expected)
        self.assertEqual(clean("ld ixh,limit - 1"), ("ld", "ixh,limit - 1"))

    def test_annotation_audit_internal_operand_spacing(self):
        result = self.run_audit(
            "ld a,( hl ) ; 7T\ninc ( ix + 1 ) ; 23T\nex ( sp ),hl ; 19T\n"
        )
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("estimated_static_tstates_single_pass: 49", result.stdout)
        self.assertEqual(result.stdout.count("match:"), 3)
        result = self.run_audit(
            "ld a,( hl ) ; 13T\ninc ( ix + 1 ) ; 4T\nex ( sp ),hl ; 4T\n"
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout.count("mismatch:"), 3)

    def test_index_halves_and_sll_timings(self):
        cases = {"sll a": 8, "sll (hl)": 15, "sll (ix+1)": 23,
                 "sll (iy-2),b": 23, "ld h,(ix+1)": 19,
                 "ld (iy-2),l": 19, "out (c),0": 12}
        for pair in ("ix", "iy"):
            for half in (pair + "h", pair + "l"):
                for register in ("a", "b", "c", "d", "e", pair + "h", pair + "l"):
                    cases[f"ld {register},{half}"] = 8
                    cases[f"ld {half},{register}"] = 8
                for immediate in ("0", "$ff", "255", "limit-1"):
                    cases[f"ld {half},{immediate}"] = 11
                for op in ("inc", "dec"):
                    cases[f"{op} {half}"] = 8
                for op in ("add", "adc", "sbc", "sub", "and", "or", "xor", "cp"):
                    cases[f"{op} a,{half}"] = 8
                    cases[f"{op} {half}"] = 8
        for source, expected in cases.items():
            with self.subTest(source=source):
                self.assertEqual(estimate(*clean(source)), expected)

    def test_unencodable_index_halves_and_sll_are_unknown(self):
        for source in ("ld ixh,iyl", "ld iyh,ixl", "ld h,ixh", "ld iyl,l",
                       "ld ixh,(hl)", "ld ixh,(ix+1)", "ld (iy+1),iyl",
                       "ld ixh,bc", "ld ixh,", "inc ixh,a", "add ixh,a",
                       "bit 0,ixh", "push iyl", "sll ixh", "sll (hl),a",
                       "sll a,b", "sll 3", "sll (ix+1),ixh"):
            with self.subTest(source=source):
                self.assertIsNone(estimate(*clean(source)))

    def test_annotation_audit_undocumented_timings(self):
        result = self.run_audit("ld a,ixh ; 8T\ninc iyl ; 8T\nsll a ; 8T\n")
        self.assertEqual(result.returncode, 0, result.stdout)
        result = self.run_audit("ld a,ixh ; 7T\ninc ixh ; 4T\nld ixh,iyl ; 8T\n")
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout.count("mismatch:"), 2)
        self.assertIn("unknown:", result.stdout)

    def run_audit(self, source):
        with tempfile.TemporaryDirectory() as tmp:
            asm = Path(tmp) / "audit.asm"
            asm.write_text(source, encoding="utf-8")
            return subprocess.run(
                [sys.executable, str(MODULE), "--audit-annotations", str(asm)],
                text=True, capture_output=True,
            )

    def test_annotation_audit_fixed_match(self):
        result = self.run_audit("nop ; 4T\n")
        self.assertEqual(result.returncode, 0)
        self.assertIn("match", result.stdout)

    def test_annotation_audit_conditional_pair_and_partial(self):
        result = self.run_audit("jr nz,target ; 12/7T\njr z,target ; 7T\n")
        self.assertEqual(result.returncode, 0)
        self.assertIn("partial", result.stdout)

    def test_annotation_audit_named_forms_djnz_and_equal_jp(self):
        result = self.run_audit(
            "jr nz,target ; taken 12T, not-taken 7T\n"
            "jr z,target ; not-taken 7T, taken 12T\n"
            "djnz loop ; 13/8T\n"
            "jp nz,target ; 10T\n"
        )
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout.count("match:"), 4)

    def test_annotation_audit_checks_the_named_branch(self):
        valid = self.run_audit("jr nz,loop ; taken 12T\njr nz,loop ; not-taken 7T\n")
        self.assertEqual(valid.returncode, 0, valid.stdout)
        self.assertEqual(valid.stdout.count("partial:"), 2)
        invalid = self.run_audit("jr nz,loop ; taken 7T\njr nz,loop ; not taken 12T\n")
        self.assertEqual(invalid.returncode, 1, invalid.stdout)
        self.assertEqual(invalid.stdout.count("mismatch:"), 2)

    def test_annotation_audit_rejects_invalid_or_ambiguous_timings(self):
        result = self.run_audit("jr pe,loop ; 12/7T\nnop : nop ; 99T\nnop : nop ; ordinary comment\n")
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertEqual(result.stdout.count("unknown:"), 2)

    def test_annotation_audit_named_semicolon_requires_units(self):
        result = self.run_audit("jr nz,target ; taken 12T; not-taken 7T\n")
        self.assertEqual(result.returncode, 0)
        self.assertIn("match", result.stdout)
        result = self.run_audit("jr nz,target ; taken 12T, not-taken 7\n")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("unknown", result.stdout)

    def test_annotation_audit_swapped_wrong_unknown_fail(self):
        result = self.run_audit("jr nz,target ; 7/12T\n")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("mismatch", result.stdout)
        result = self.run_audit("mystery ; 4T\n")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("unknown", result.stdout)

    def test_legacy_invocation_unchanged(self):
        with tempfile.TemporaryDirectory() as tmp:
            asm = Path(tmp) / "legacy.asm"
            asm.write_text("nop ; 4T\n", encoding="utf-8")
            result = subprocess.run([sys.executable, str(MODULE), str(asm)], text=True, capture_output=True)
        self.assertEqual(result.returncode, 0)
        self.assertIn("estimated_static_tstates_single_pass: 4", result.stdout)
        self.assertNotIn("annotation_audit:", result.stdout)
    def test_distinguishes_common_ld_forms(self):
        with tempfile.TemporaryDirectory() as tmp:
            asm = Path(tmp) / "demo.asm"
            asm.write_text(
                "ld a,b\n"
                "ld a,(hl)\n"
                "ld a,(ix+1)\n"
                "ld sp,hl\n",
                encoding="utf-8",
            )
            out = subprocess.check_output([sys.executable, str(MODULE), str(asm)], text=True)
            self.assertIn("estimated_static_tstates_single_pass: 36", out)

    def test_corrects_indirect_indexed_and_repeat_timings(self):
        with tempfile.TemporaryDirectory() as tmp:
            asm = Path(tmp) / "timings.asm"
            asm.write_text(
                "jp (hl)\n"
                "ld hl,($1234)\n"
                "adc hl,bc\n"
                "bit 0,(hl)\n"
                "ex (sp),ix\n"
                "ldir\n",
                encoding="utf-8",
            )
            out = subprocess.check_output([sys.executable, str(MODULE), str(asm)], text=True)
            self.assertIn("estimated_static_tstates_single_pass: 86", out)
            self.assertIn("total=21*(iterations-1)+16", out)

    def test_index_stack_immediates_io_and_partial_total(self):
        with tempfile.TemporaryDirectory() as tmp:
            asm = Path(tmp) / "forms.asm"
            asm.write_text(
                "push ix\n"
                "pop iy\n"
                "and $7f\n"
                "add a,1\n"
                "in a,(c)\n"
                "out (c),a\n"
                "ret nz\n"
                "ld a,i\n"
                "unknown_op\n",
                encoding="utf-8",
            )
            out = subprocess.check_output([sys.executable, str(MODULE), str(asm)], text=True)
            self.assertIn("estimated_static_tstates_single_pass: 87", out)
            self.assertIn("warning: total excludes unknown opcodes", out)

    def test_standard_z80_and_z80n_instructions_are_timed(self):
        cases = {
            "cpl": 4,
            "scf": 4,
            "ccf": 4,
            "daa": 4,
            "neg": 8,
            "reti": 14,
            "retn": 14,
            "rld": 18,
            "rrd": 18,
            "im 2": 8,
            "rlc b": 8,
            "rrc (hl)": 15,
            "rlc (ix+2)": 23,
            "mul d,e": 8,
            "swapnib": 8,
            "mirror a": 8,
            "pixelad": 8,
            "pixeldn": 8,
            "setae": 8,
            "add hl,a": 8,
            "add de,$1234": 16,
            "nextreg $50,a": 17,
            "nextreg $50,$01": 20,
            "ldirx": 16,
        }
        for source, expected in cases.items():
            with self.subTest(source=source):
                self.assertEqual(estimate(*clean(source)), expected)

    def test_rejects_illegal_forms_and_supports_push_imm_and_1op_alu(self):
        self.assertEqual(estimate(*clean("push $1234")), 23)
        self.assertEqual(estimate(*clean("add (ix+1)")), 19)
        self.assertEqual(estimate(*clean("adc (hl)")), 7)
        self.assertEqual(estimate(*clean("sbc 5")), 7)
        self.assertEqual(estimate(*clean("ld a,(arr_ix+1)")), 13)
        for bad in ("ld bc,hl", "ld ix,hl", "ld b,(nn)", "adc ix,bc", "add de,bc", "jr pe,loop"):
            with self.subTest(bad=bad):
                self.assertIsNone(estimate(*clean(bad)))

    def test_listing_stripping_colon_splitting_and_audit_annotations(self):
        with tempfile.TemporaryDirectory() as tmp:
            lst = Path(tmp) / "out.lst"
            lst.write_text(
                "  10  8000  00 3E 05  loop: nop : ld a,5\n"
                "  11  8003  CD 10 80  call target\n",
                encoding="utf-8",
            )
            out = subprocess.check_output([sys.executable, str(MODULE), str(lst)], text=True)
            self.assertIn("estimated_static_tstates_single_pass: 28", out)
        res = self.run_audit(
            "call m ; 17T\n"
            "ldir ; 21/16T\n"
            "nop ; advance for next cycle\n"
        )
        self.assertEqual(res.returncode, 0, res.stdout)
        self.assertEqual(res.stdout.count("match:"), 2)
        self.assertNotIn("unknown:", res.stdout)

if __name__ == "__main__":
    unittest.main()
