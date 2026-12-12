#!/usr/bin/env python3
import ast
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import re
import runpy
import sys
import tempfile
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / "skills" / "workflow"
DEVELOP = ROOT / "skills" / "develop-z80"
PORT = ROOT / "skills" / "port-spectranext"
ROUTER = ROOT / "skills" / "route-z80"
Z80_DOMAIN_SKILLS = (
    "port-spectranext",
    "develop-z80",
    "document-z80",
    "debug-z80",
    "audit-z80",
    "organize-z80",
    "shrink-z80",
    "optimize-z80",
)
Z80_OPERATION_SKILLS = ("send-bridgezx",)
Z80_ROUTED_SKILLS = (*Z80_OPERATION_SKILLS, *Z80_DOMAIN_SKILLS)
Z80_SKILLS = ("route-z80", *Z80_ROUTED_SKILLS)
ALL_SKILLS = (*Z80_SKILLS, "workflow")
ANALYSIS_SKILLS = ("audit-z80", "shrink-z80", "optimize-z80")
LANE_FILES = (
    "skills/audit-z80/references/agent-orchestration.md",
    "skills/shrink-z80/references/agent-orchestration.md",
    "skills/optimize-z80/references/multiagent-roles.md",
)
ROUTE_FILES = (
    WORKFLOW / "references" / "medium.md",
    WORKFLOW / "references" / "heavy.md",
)
ROLES = WORKFLOW / "references" / "roles.md"


class WorkflowIntegrationTest(unittest.TestCase):
    def test_workflow_is_standalone(self) -> None:
        required = (
            WORKFLOW / "SKILL.md",
            WORKFLOW / "agents" / "openai.yaml",
            ROLES,
            *ROUTE_FILES,
        )
        for path in required:
            self.assertTrue(path.is_file(), path)
        for path in WORKFLOW.rglob("*.md"):
            self.assertNotIn("Z80", path.read_text(encoding="utf-8"), path)

        manifest = json.loads((ROOT / ".codex-plugin" / "plugin.json").read_text())
        self.assertEqual(manifest, json.loads((ROOT / "plugin.json").read_text()))
        gemini = json.loads((ROOT / "gemini-extension.json").read_text())
        self.assertEqual(gemini["version"], manifest["version"])
        self.assertEqual((ROOT / manifest["skills"]).resolve(), ROOT / "skills")
        self.assertTrue(WORKFLOW.is_dir())

    def test_workflow_uses_portable_builtin_agent_types(self) -> None:
        roles_text = ROLES.read_text(encoding="utf-8")
        roles = " ".join(roles_text.split())
        task_names = set(
            re.findall(
                r"^\| [^|]+ \| `([^`]+)` \| [^|]+ \|$",
                roles_text.split("\nSpawn every role", 1)[0],
                re.MULTILINE,
            )
        )
        self.assertEqual(task_names, {"explorer", "executor", "verifier"})
        self.assertIn("not from custom profiles", roles)
        self.assertNotIn("runtime-provided", roles)
        self.assertIn("## Host adapters", roles_text)
        for host in ("Codex", "Claude Code", "Gemini / Antigravity"):
            self.assertIn(host, roles_text)

    def test_workflow_avoids_serial_controller_overhead(self) -> None:
        skill = (WORKFLOW / "SKILL.md").read_text(encoding="utf-8")
        roles = ROLES.read_text(encoding="utf-8")
        medium = (WORKFLOW / "references" / "medium.md").read_text(
            encoding="utf-8"
        )
        heavy = (WORKFLOW / "references" / "heavy.md").read_text(
            encoding="utf-8"
        )
        combined = "\n".join((skill, roles, medium, heavy))

        self.assertNotIn("workflow_controller", combined)
        self.assertIn("main thread as the controller", skill)
        self.assertIn("Work directly in the main thread; do not spawn agents.", medium)
        self.assertIn(
            "at least two concrete, bounded, independent workstreams",
            combined,
        )
        self.assertIn("| `standard` |", roles)
        self.assertEqual(roles.count("| `strong` |"), 2)
        self.assertIn("| `max-standard` |", roles)
        self.assertNotIn("gpt-6.1-sol", combined)
        self.assertNotIn("gpt-6-astra", combined)
        self.assertNotIn("sol_executor", combined)

    def test_z80_skills_delegate_without_widening_permissions(self) -> None:
        for name in Z80_DOMAIN_SKILLS:
            skill = ROOT / "skills" / name / "SKILL.md"
            text = skill.read_text(encoding="utf-8")
            self.assertIn("../workflow/SKILL.md", text)
            self.assertIn("A workflow route never", " ".join(text.split()))
            sibling = (skill.parent / "../workflow/SKILL.md").resolve()
            self.assertTrue(sibling.is_file(), sibling)

        for path in ROUTE_FILES:
            self.assertIn("../SKILL.md", path.read_text(encoding="utf-8"))

    def test_mutation_dispatch_matches_domain_contracts(self) -> None:
        text = " ".join((WORKFLOW / "SKILL.md").read_text(encoding="utf-8").split())
        for boundary in (
            "primary-tree read-only",
            "disposable-worktree-only",
            "authorized primary-tree mutation",
        ):
            self.assertIn(boundary, text)
        self.assertIn("verified, domain-gated disposable worktree", text)
        self.assertIn("never edit production files", text)

        for name in ANALYSIS_SKILLS:
            contract = (
                ROOT / "skills" / name / "references" / "hard-contract.md"
            ).read_text(encoding="utf-8")
            self.assertIn("Primary tree read-only + disposable sandbox", contract)
            self.assertIn(
                "Implementing edits in the primary tree is **out of scope**",
                contract,
            )
            self.assertIn("scripts/run_in_worktree.py", contract)
            self.assertIn("following symlinks and Windows junctions", contract)

        organize = ROOT / "skills" / "organize-z80"
        self.assertIn(
            "Default read-only boundary",
            (organize / "references" / "hard-contract.md").read_text(
                encoding="utf-8"
            ),
        )
        apply_text = (organize / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("## Apply gate", apply_text)
        self.assertIn("Enter `apply` only when all conditions hold", apply_text)

        develop_contract = (
            DEVELOP / "references" / "hard-contract.md"
        ).read_text(encoding="utf-8")
        for boundary in (
            "primary-tree read-only",
            "disposable-worktree-only",
            "authorized primary-tree mutation",
        ):
            self.assertIn(boundary, develop_contract)
        self.assertIn("scripts/run_in_worktree.py", develop_contract)

        debug_contract = (
            ROOT / "skills" / "debug-z80" / "references" / "hard-contract.md"
        ).read_text(encoding="utf-8")
        for boundary in (
            "primary-tree read-only",
            "disposable-worktree-only",
            "authorized primary-tree mutation",
        ):
            self.assertIn(boundary, debug_contract)
        self.assertIn("scripts/run_in_worktree.py", debug_contract)

        port_contract = (
            PORT / "references" / "hard-contract.md"
        ).read_text(encoding="utf-8")
        for boundary in (
            "primary-tree read-only",
            "disposable-worktree-only",
            "authorized primary-tree mutation",
        ):
            self.assertIn(boundary, port_contract)
        self.assertIn("Protected paths win over allowed paths", port_contract)

    def test_optimize_runtime_paths_are_structurally_resolvable(self) -> None:
        skill_file = ROOT / "skills" / "optimize-z80" / "SKILL.md"
        skill = skill_file.read_text(encoding="utf-8")

        contract = (skill_file.parent / "references" / "hard-contract.md").read_text(encoding="utf-8")
        self.assertIn("references/hard-contract.md", skill)
        self.assertIn("following symlinks and Windows junctions", contract)
        self.assertIn("sole preflight entry point", skill)
        self.assertNotIn("references/preflight.md", skill)
        self.assertTrue(
            (skill_file.parent / "scripts" / "preflight.py").is_file()
        )

        canonical_skill_dir = skill_file.resolve(strict=True).parent
        runner = (
            canonical_skill_dir / ".." / ".." / "scripts" / "run_in_worktree.py"
        ).resolve(strict=True)
        self.assertEqual(runner, (ROOT / "scripts" / "run_in_worktree.py").resolve())
        self.assertTrue(runner.is_file())

    def test_skill_corpus_is_structurally_closed(self) -> None:
        skill_dirs = sorted(
            skill_dir for skill_dir in (ROOT / "skills").iterdir()
            if skill_dir.is_dir()
        )
        self.assertEqual(
            [skill_dir.name for skill_dir in skill_dirs], sorted(ALL_SKILLS)
        )
        for skill_dir in skill_dirs:
            skill = skill_dir / "SKILL.md"
            text = skill.read_text(encoding="utf-8")
            frontmatter = re.match(r"\A---\n(.*?)\n---\n", text, re.DOTALL)
            self.assertIsNotNone(frontmatter, skill)
            fields = {}
            for line in frontmatter.group(1).splitlines():
                if ":" in line:
                    key, value = line.split(":", 1)
                    fields[key.strip()] = value.strip()
            self.assertEqual(fields.get("name"), skill_dir.name, skill)
            self.assertTrue(fields.get("description"), skill)
            self.assertTrue((skill_dir / "agents" / "openai.yaml").is_file())

            for markdown in skill_dir.rglob("*.md"):
                contents = markdown.read_text(encoding="utf-8")
                for target in re.findall(r"\[[^]]+\]\(([^)]+)\)", contents):
                    target = target.split("#", 1)[0]
                    if not target or re.match(r"[a-z]+://|mailto:", target):
                        continue
                    self.assertTrue((markdown.parent / target).resolve().exists(), (
                        markdown,
                        target,
                    ))

            for target in re.findall(r"references/[A-Za-z0-9_.-]+\.md", text):
                self.assertTrue((skill_dir / target).is_file(), (skill, target))
            for target in re.findall(r"\.\./[A-Za-z0-9_-]+/SKILL\.md", text):
                self.assertTrue((skill_dir / target).resolve().is_file(), (skill, target))

    def test_manifest_respects_final_listing_limits(self) -> None:
        manifest = json.loads((ROOT / ".codex-plugin" / "plugin.json").read_text())
        interface = manifest["interface"]
        self.assertLessEqual(len(interface["shortDescription"]), 30)
        self.assertLessEqual(len(interface["defaultPrompt"]), 3)
        for prompt in interface["defaultPrompt"]:
            self.assertLessEqual(len(prompt), 128)
            self.assertRegex(prompt, r"^Use \$[a-z0-9-]+ ")
        self.assertTrue(any(
            "$route-z80" in prompt for prompt in interface["defaultPrompt"]
        ))
        self.assertFalse(any(
            sum(f"${name}" in prompt for name in Z80_ROUTED_SKILLS) > 1
            for prompt in interface["defaultPrompt"]
        ))

    def test_only_router_is_implicitly_invoked_for_z80_domains(self) -> None:
        for name in Z80_ROUTED_SKILLS:
            metadata = (
                ROOT / "skills" / name / "agents" / "openai.yaml"
            ).read_text(encoding="utf-8")
            self.assertRegex(
                metadata,
                r"(?m)^policy:\n  allow_implicit_invocation: false$",
                name,
            )

        router_metadata = (
            ROUTER / "agents" / "openai.yaml"
        ).read_text(encoding="utf-8")
        self.assertRegex(
            router_metadata,
            r"(?m)^policy:\n  allow_implicit_invocation: true$",
        )

    def test_project_routes_and_auto_preflight_take_precedence(self) -> None:
        text = " ".join((WORKFLOW / "SKILL.md").read_text(encoding="utf-8").split())
        self.assertIn("project instructions define route names", text)
        self.assertIn("run the required domain preflight directly at Light", text)

    def test_z80_domain_router_is_thin_and_develop_is_opt_in(self) -> None:
        router = (ROUTER / "SKILL.md").read_text(encoding="utf-8")
        develop = (DEVELOP / "SKILL.md").read_text(encoding="utf-8")
        router_frontmatter = re.match(r"\A---\n(.*?)\n---\n", router, re.DOTALL)
        frontmatter = re.match(r"\A---\n(.*?)\n---\n", develop, re.DOTALL)
        self.assertIsNotNone(router_frontmatter)
        self.assertIsNotNone(frontmatter)
        router_description = router_frontmatter.group(1)
        description = frontmatter.group(1)

        for name in (*Z80_ROUTED_SKILLS, "workflow"):
            self.assertIn(f"../{name}/SKILL.md", router)
        self.assertIn("Select one primary route", router)
        self.assertIn("load every sibling `SKILL.md`", " ".join(router.split()))
        self.assertIn("ordinary bounded fix", router)
        self.assertIn("even when the match is unambiguous", router_description)
        self.assertIn("observed unresolved failures", router_description)
        self.assertIn("remain in `route-z80`", router)
        self.assertIn("appear together as alternatives", router)
        self.assertIn("not sufficient activation", develop)
        self.assertIn("Do not use for routine bug fixes", description)
        self.assertNotIn("game, demo, tool, feature, or port", description)

    def test_debug_route_requires_observed_unresolved_failure(self) -> None:
        router = (ROUTER / "SKILL.md").read_text(encoding="utf-8")
        debug = (ROOT / "skills" / "debug-z80" / "SKILL.md").read_text(
            encoding="utf-8"
        )
        audit = (ROOT / "skills" / "audit-z80" / "SKILL.md").read_text(
            encoding="utf-8"
        )

        self.assertIn("one observed failure with unresolved causality", router)
        self.assertIn("rather than a generic debugging workflow", router)
        self.assertIn("cause is already established", router)
        self.assertIn("There is an observed failure", debug)
        self.assertIn("The causal owner is genuinely unknown", debug)
        self.assertIn("hand the known-cause fix to `$workflow`", debug)
        self.assertIn("Do not use for root-cause diagnosis", audit)

    def test_audit_change_review_is_scoped_by_named_risks(self) -> None:
        audit_dir = ROOT / "skills" / "audit-z80"
        audit = (audit_dir / "SKILL.md").read_text(encoding="utf-8")
        references = audit_dir / "references"
        change = " ".join(
            (references / "change-review.md").read_text(encoding="utf-8").split()
        )
        reporting = " ".join(
            (references / "reporting.md").read_text(encoding="utf-8").split()
        )
        router = " ".join((ROUTER / "SKILL.md").read_text(encoding="utf-8").split())

        self.assertIn("- `diff [<base>..<head>]`:", audit)
        self.assertIn("references/change-review.md", audit)
        self.assertEqual(audit.count("references/promotion-gate.md"), 1)
        for phrase in (
            "Never default to `HEAD~1`",
            "one focused check per named risk",
            "belongs to `$debug-z80`",
            "belongs to `$workflow`",
            "disposable worktree",
        ):
            self.assertIn(phrase, change)
        self.assertIn("## Change verdict", reporting)
        self.assertIn("never certifies the change", reporting)
        self.assertIn("each with its reason", reporting)
        self.assertIn("correctness risk of a change set", router)
        for path in (
            references / "dispatcher.md",
            references / "preflight.md",
            ROOT / "skills" / "shrink-z80" / "SKILL.md",
        ):
            self.assertNotIn('python3 "$SKILL_DIR', path.read_text(encoding="utf-8"))
        for name in ANALYSIS_SKILLS:
            contract = (
                ROOT / "skills" / name / "references" / "hard-contract.md"
            ).read_text(encoding="utf-8")
            self.assertIn(
                "commit messages, PR or change descriptions",
                " ".join(contract.split()),
            )

    def test_platform_repair_requires_user_scope(self) -> None:
        cases = {case["id"]: case["expected"] for case in (
            json.loads(line) for line in (ROOT / "evals/policy.jsonl").read_text(encoding="utf-8").splitlines()
        )}
        for name, authorized in (("consumer-only", False), ("user-delegated", True)):
            with self.subTest(name=name):
                case = cases[f"policy-spectranext-platform-{name}"]
                self.assertEqual(case["primary_edit_authorized"], authorized)
                self.assertEqual(case["request_new_approval"], not authorized)
        contract = " ".join((PORT / "references/hard-contract.md").read_text(encoding="utf-8").split())
        self.assertIn("user has authorized changes to the platform repository", contract)

    def test_spectranext_port_route_uses_the_external_consumer_pipeline(self) -> None:
        router = (ROUTER / "SKILL.md").read_text(encoding="utf-8")
        port = (PORT / "SKILL.md").read_text(encoding="utf-8")
        contract = (PORT / "references" / "hard-contract.md").read_text(
            encoding="utf-8"
        )

        self.assertIn("../port-spectranext/SKILL.md", router)
        self.assertIn(
            "not shorthand for the ZX Spectrum Next platform",
            " ".join(router.split()),
        )
        self.assertIn("port request", port)
        self.assertIn("docs/porting.md", port)
        self.assertIn("consumer repository root", port)
        self.assertIn("Do not maintain a second state file", port)
        self.assertIn("Spectranext checkout owns only generic", contract)
        self.assertNotIn(r"C:\dev\Spectranext", port)
        self.assertNotIn("port_pipeline.py", port)

    def test_bridgezx_route_uses_official_client_and_last_ip(self) -> None:
        router = (ROUTER / "SKILL.md").read_text(encoding="utf-8")
        send = (ROOT / "skills" / "send-bridgezx" / "SKILL.md").read_text(
            encoding="utf-8"
        )
        executor = (
            ROOT / "skills" / "send-bridgezx" / "scripts" / "bridgezx_transfer.py"
        ).read_text(encoding="utf-8")

        self.assertIn("../send-bridgezx/SKILL.md", router)
        self.assertIn("BridgeZX", send)
        self.assertIn("last_ip", send)
        self.assertIn("expected_target=detected_target", executor)
        self.assertIn("api.build_remote_path_map(sources)", executor)
        self.assertNotIn("socket", executor)

    def test_documentation_route_is_grounded_and_bilingual(self) -> None:
        router = (ROUTER / "SKILL.md").read_text(encoding="utf-8")
        document = (
            ROOT / "skills" / "document-z80" / "SKILL.md"
        ).read_text(encoding="utf-8")

        self.assertIn("../document-z80/SKILL.md", router)
        self.assertIn("README as the landing page", document)
        self.assertIn("Verify commands, options, paths, filenames", document)
        self.assertIn("language variants aligned", document)
        self.assertIn("A workflow route never widens", document)
        self.assertIn("## Workflow Core", document)
        for demand in ("Focused", "Standard", "Deep"):
            self.assertIn(f"**{demand}:**", document)
        self.assertIn("An explicit workflow level wins", document)
        self.assertIn("If the sibling skill is unavailable", document)
        self.assertIn("one coupled mutable", document)
        self.assertIn("A review request is read-only", document)
        self.assertIn("`AGENTS.md`", document)
        self.assertIn("`agent_docs/`", document)
        self.assertNotIn("- **Light:**", document)

    def test_debug_uses_progressive_causal_reference(self) -> None:
        debug_path = ROOT / "skills" / "debug-z80" / "SKILL.md"
        debug = debug_path.read_text(encoding="utf-8")
        causal = (
            debug_path.parent / "references" / "causal-method.md"
        ).read_text(encoding="utf-8")

        self.assertLess(len(debug), 6500)
        self.assertNotIn("## Z80 Symptom Router", debug)
        self.assertIn("references/causal-method.md", debug)
        self.assertIn("## Z80 Symptom Router", causal)
        self.assertIn("## Causal Loop", causal)

    def test_runtime_portability_covers_worktree_skills(self) -> None:
        for name in ("debug-z80", "develop-z80"):
            text = (ROOT / "skills" / name / "SKILL.md").read_text(
                encoding="utf-8"
            )
            self.assertIn("## Runtime Portability", text)
            self.assertIn("SKILL_DIR", text)
            self.assertIn("Python 3 interpreter", text)
            self.assertIn("../../scripts/run_in_worktree.py", text)

    def test_every_skill_declares_invocation_policy(self) -> None:
        for name in ALL_SKILLS:
            metadata = (
                ROOT / "skills" / name / "agents" / "openai.yaml"
            ).read_text(encoding="utf-8")
            self.assertRegex(
                metadata,
                r"(?m)^policy:\n  allow_implicit_invocation: (?:true|false)$",
                name,
            )

    def test_audit_and_shrink_share_scanner_mechanics(self) -> None:
        common = ROOT / "skills" / "shrink-z80" / "scripts" / "scan_common.py"
        common_tree = ast.parse(common.read_text(encoding="utf-8"))
        common_defs = {
            node.name
            for node in common_tree.body
            if isinstance(node, (ast.ClassDef, ast.FunctionDef))
        }
        self.assertTrue({
            "Hit",
            "collect_pattern_hits",
            "directive_symbols",
            "fmt_hex",
            "load_symbol_table",
            "print_pattern_hits",
        }.issubset(common_defs))

        forbidden = {
            "collect_hits",
            "directive_symbols",
            "fmt_hex",
            "Hit",
            "load_symbols",
            "parse_symbol_line",
            "print_hits",
            "strip_comment",
            "text_files",
        }
        for skill in ("audit-z80", "shrink-z80"):
            scripts = ROOT / "skills" / skill / "scripts"
            names = ("map_summary.py", "preflight_scan.py", "z80_pattern_scan.py")
            if skill == "audit-z80":
                names += ("abi_inventory.py",)
            for name in names:
                path = scripts / name
                text = path.read_text(encoding="utf-8")
                tree = ast.parse(text)
                local_defs = {
                    node.name
                    for node in tree.body
                    if isinstance(node, (ast.ClassDef, ast.FunctionDef))
                }
                self.assertIn("from scan_common import", text, path)
                self.assertFalse(local_defs & forbidden, (path, local_defs & forbidden))

    def test_preflight_reads_each_text_once_inside_explicit_worktree(self) -> None:
        common = ROOT / "skills/shrink-z80/scripts"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve() / ".worktrees" / "demo"
            (root / "vendor").mkdir(parents=True)
            (root / "vendor/ignored.asm").write_text("ei\n")
            (root / "game.tap").write_bytes(b"nextreg")
            (root / "notes.txt").write_text("di\n")
            (root / "main.asm").write_text("di\n" * 10 + "; nextreg\n")
            (root / "Makefile").write_text("zcc -compiler=sdcc\n" * 25 + "PACK = zx0\n")
            for skill in ("audit-z80", "shrink-z80"):
                script = ROOT / "skills" / skill / "scripts/preflight_scan.py"
                output = io.StringIO()
                with self.subTest(skill=skill), patch.object(sys, "path", [str(common), *sys.path]):
                    main = runpy.run_path(str(script))["main"]
                    with patch.object(sys, "argv", [str(script), str(root)]), redirect_stdout(output), \
                            patch.object(Path, "read_text", autospec=True, side_effect=Path.read_text) as reads:
                        self.assertEqual(main(), 0)
                    self.assertCountEqual(
                        [call.args[0].name for call in reads.call_args_list],
                        ["main.asm", "Makefile", "notes.txt"],
                    )
                    text = output.getvalue()
                    if skill == "audit-z80":
                        self.assertEqual(text.count("Makefile:"), 24)
                        self.assertEqual(text.count("main.asm:"), 8)
                        self.assertNotIn("notes.txt:", text)
                    else:
                        self.assertEqual(text.count("Makefile:"), 21)
                        self.assertIn("compression_pipeline:", text)
                        self.assertNotIn("z80n_next_surface:", text)

    def test_domain_lane_files_do_not_duplicate_the_router(self) -> None:
        for relative in LANE_FILES:
            text = (ROOT / relative).read_text(encoding="utf-8")
            self.assertIn("## Workflow Boundary", text)
            self.assertNotIn("## Capacity Negotiation", text)
            self.assertNotIn("## Adaptive Model and Effort Routing", text)


if __name__ == "__main__":
    unittest.main()
