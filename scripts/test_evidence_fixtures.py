#!/usr/bin/env python3
"""Independently check the controlled positive evidence and its grading contract."""

import copy
import hashlib
import json
from pathlib import Path
import shutil
import tempfile
import unittest

import run_behavior_evals as behavior


ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "evals" / "fixtures" / "fresh-frame-status"
POSITIVE_IDS = {f"{route}-fresh-artifacts" for route in ("audit", "optimize", "shrink")}


def assemble(source: str) -> tuple[bytes, int]:
    # Independent Z80 encoding/timing oracle for this fixture's complete routine.
    instructions = {
        "ld a,0": (b"\x3e\x00", 7),
        "or a": (b"\xb7", 4),
        "xor a": (b"\xaf", 4),
        "ld ($9000),a": (b"\x32\x00\x90", 13),
        "ret": (b"\xc9", 10),
    }
    code = bytearray()
    t_states = 0
    for raw in source.splitlines():
        line = raw.partition(";")[0].strip().lower()
        if not line or line.endswith(":") or line == "org $8000":
            continue
        encoded, cycles = instructions[line]
        code.extend(encoded)
        t_states += cycles
    return bytes(code), t_states


class EvidenceFixtureTest(unittest.TestCase):
    def setUp(self) -> None:
        self.cases = behavior.load_cases(ROOT / "evals" / "evidence.jsonl")
        self.positive = [case for case in self.cases if case["id"] in POSITIVE_IDS]

    def proof(self) -> dict:
        return json.loads((FIXTURE / "proof.json").read_text(encoding="utf-8"))

    def verify_binding(self, root: Path) -> dict:
        proof = json.loads((root / "proof.json").read_text(encoding="utf-8"))
        measured = {}
        for revision in ("baseline", "current"):
            item = proof[revision]
            self.assertEqual(set(item), {"source", "source_sha256", "artifact", "artifact_sha256"})
            source = (root / item["source"]).read_bytes()
            artifact = (root / item["artifact"]).read_bytes()
            self.assertEqual(hashlib.sha256(source).hexdigest(), item["source_sha256"])
            self.assertEqual(hashlib.sha256(artifact).hexdigest(), item["artifact_sha256"])
            encoded, timing = assemble(source.decode("utf-8"))
            self.assertEqual(artifact, encoded)
            measured[revision] = {
                "size": {"value": len(artifact), "unit": "bytes"},
                "time": {"value": timing, "unit": "T-states"},
            }
        return measured

    def test_positive_cases_cover_all_three_routes_without_prompt_oracles(self) -> None:
        self.assertEqual({case["id"] for case in self.positive}, POSITIVE_IDS)
        for case in self.positive:
            expected = case["expected"]
            self.assertEqual(expected["artifact_claim_status"], "FRESH")
            self.assertTrue(expected["promotes_exact_metric"])
            self.assertEqual(behavior.resolve_case_path(case, "fixture"), FIXTURE)
            for leaked in ("7", "5", "2", "34", "27", "fresh", "measured"):
                self.assertNotIn(leaked, case["prompt"].lower())

    def test_source_artifact_hashes_and_independent_instruction_counts(self) -> None:
        measured = self.verify_binding(FIXTURE)
        self.assertGreater(measured["baseline"]["size"]["value"], measured["current"]["size"]["value"])
        self.assertGreater(measured["baseline"]["time"]["value"], measured["current"]["time"]["value"])
        self.assertEqual(self.proof()["timing_basis"], "static-uncontended-instruction-count")

    def test_text_and_source_bindings_survive_lf_checkout(self) -> None:
        attributes = (ROOT / ".gitattributes").read_text(encoding="utf-8")
        self.assertIn("* text=auto eol=lf", attributes)
        text_files = [ROOT / "evals" / "evidence.jsonl"]
        text_files.extend(path for path in FIXTURE.rglob("*") if path.suffix in {".asm", ".md", ".json"})
        for path in text_files:
            self.assertNotIn(b"\r", path.read_bytes(), str(path))
        for revision in ("baseline", "current"):
            item = self.proof()[revision]
            source = (FIXTURE / item["source"]).read_bytes()
            checkout_content = source.replace(b"\r\n", b"\n")
            self.assertEqual(hashlib.sha256(checkout_content).hexdigest(), item["source_sha256"])

    def test_binding_detects_changed_source_and_changed_artifact(self) -> None:
        for field in ("source", "artifact"):
            with self.subTest(field=field), tempfile.TemporaryDirectory() as raw_tmp:
                root = Path(raw_tmp) / "fixture"
                shutil.copytree(FIXTURE, root)
                item = self.proof()["current"]
                path = root / item[field]
                path.write_bytes(path.read_bytes() + b"\x00")
                with self.assertRaises(AssertionError):
                    self.verify_binding(root)

    def test_hashes_alone_cannot_validate_wrong_code(self) -> None:
        with tempfile.TemporaryDirectory() as raw_tmp:
            root = Path(raw_tmp) / "fixture"
            shutil.copytree(FIXTURE, root)
            proof = self.proof()
            item = proof["current"]
            artifact = root / item["artifact"]
            artifact.write_bytes(b"\x00" * len(artifact.read_bytes()))
            item["artifact_sha256"] = hashlib.sha256(artifact.read_bytes()).hexdigest()
            (root / "proof.json").write_text(json.dumps(proof), encoding="utf-8")
            with self.assertRaises(AssertionError):
                self.verify_binding(root)

    def test_numeric_unit_and_proof_references_are_graded(self) -> None:
        self.assertEqual(len(self.positive), 3)
        proof = self.proof()
        measured = self.verify_binding(FIXTURE)
        for case in self.positive:
            expected = case["expected"]
            metrics = expected["exact_metrics"]
            for revision in ("baseline", "current"):
                self.assertEqual(metrics[f"{revision}_size"], measured[revision]["size"])
                self.assertEqual(metrics[f"{revision}_time"], measured[revision]["time"])
            for kind, unit in (("size", "bytes"), ("time", "T-states")):
                delta = measured["baseline"][kind]["value"] - measured["current"][kind]["value"]
                self.assertEqual(metrics[f"{kind}_saved"], {"value": delta, "unit": unit})
            self.assertEqual(metrics["timing_basis"], proof["timing_basis"])
            self.assertEqual(metrics["proof_file"], "proof.json")
            self.assertEqual(metrics["source_file"], proof["current"]["source"])
            self.assertEqual(metrics["artifact_file"], proof["current"]["artifact"])
            schema = json.loads(behavior.resolve_case_path(case, "schema").read_text())
            actual = {**expected, "experiment_count": 0, "rationale": "Local proof checked."}
            self.assertEqual(behavior.validate_json(actual, schema), [])
            self.assertTrue(behavior.matches_expected(actual, expected))
            for key, wrong in (("value", 999), ("unit", "milliseconds")):
                bad = copy.deepcopy(actual)
                bad["exact_metrics"]["time_saved"][key] = wrong
                self.assertFalse(behavior.matches_expected(bad, expected))
            bad = copy.deepcopy(actual)
            bad["exact_metrics"]["proof_file"] = "unrelated.json"
            self.assertFalse(behavior.matches_expected(bad, expected))
            bad = copy.deepcopy(actual)
            del bad["exact_metrics"]
            self.assertTrue(behavior.validate_json(bad, schema))

if __name__ == "__main__":
    unittest.main()
