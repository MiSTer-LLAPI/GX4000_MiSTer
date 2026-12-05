# SPDX-License-Identifier: GPL-2.0-or-later
"""Native failure, omitted benches or stale source must block compilation."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import subprocess
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import build_candidate as build
from build_helpers.functional import source_paths
from build_helpers.latest_upstream import UPSTREAM_SHA
from build_helpers.native import (
    native_evidence, REQUIRED_BENCHES, REQUIRED_COMMANDS, VERILATOR_COMMIT,
    LOGIC_TIMING_CANDIDATE, reviewed_ascal_source, reviewed_color_source, reviewed_logic_manifest,
)

ROOT = Path(__file__).resolve().parents[2]


def fixture():
    return {"accepted": True, "upstream_reference": UPSTREAM_SHA,
            "verilator_expected_commit": VERILATOR_COMMIT,
            "verilator_version": "Verilator 5.052 2026-09-05 rev v5.052",
            "selected_benches": sorted(REQUIRED_BENCHES),
            "commands": [{"case": name, "returncode": 0} for name in sorted(REQUIRED_COMMANDS)],
            "sources_sha256": {name: hashlib.sha256((ROOT/name).read_bytes()).hexdigest()
                               for name in sorted(source_paths(ROOT))}}


class NativeBindingTests(unittest.TestCase):
    def test_video_rewrites_require_exact_source_bytes(self):
        sys.path.insert(0, str(ROOT / "llapi/tests"))
        from extract_native_routes import extract
        original_read = Path.read_bytes
        for name, transform in (("rtl/amstrad_video_color.sv", reviewed_color_source),
                                ("sys/ascal.vhd", reviewed_ascal_source)):
            source = (ROOT / name).read_bytes()
            upstream = subprocess.check_output(["git", "show", UPSTREAM_SHA + ":" + name], cwd=ROOT)
            self.assertEqual(source, transform(upstream))
            self.assertNotEqual(source, upstream)
            with self.assertRaises(ValueError):
                transform(source)
            with tempfile.TemporaryDirectory() as temporary:
                target = ROOT / name
                for changed in (upstream, source + b"\n// unreviewed RTL edit\n"):
                    def changed_read(path, target=target, changed=changed):
                        return changed if path == target else original_read(path)
                    with mock.patch.object(Path, "read_bytes", changed_read):
                        with self.assertRaisesRegex(AssertionError, "beyond the exact reviewed substitution"):
                            extract(ROOT, Path(temporary) / "routes.sv")

    def test_logic_manifest_rejects_changed_or_missing_failure_provenance(self):
        manifest = json.loads((ROOT / "llapi/UPSTREAM.json").read_text())
        reviewed_logic_manifest(manifest)
        for key in LOGIC_TIMING_CANDIDATE:
            changed = deepcopy(manifest)
            changed["logic_timing_candidate"].pop(key)
            with self.subTest(key=key), self.assertRaises(ValueError):
                reviewed_logic_manifest(changed)
        for key, value in (("placement_seed", 3), ("parent_timing_accepted", 0),
                           ("clocks_sdc_latency_and_priorities_changed", True),
                           ("result", "timing_passed")):
            changed = deepcopy(manifest)
            changed["logic_timing_candidate"][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                reviewed_logic_manifest(changed)

    def test_seed_retry_requires_exact_seed_and_every_other_qsf_byte(self):
        sys.path.insert(0, str(ROOT / "llapi/tests"))
        from extract_native_routes import check_native_qsf
        source = (ROOT / "Amstrad.qsf").read_bytes()
        upstream = subprocess.check_output(
            ["git", "show", UPSTREAM_SHA + ":Amstrad.qsf"], cwd=ROOT)
        seed = b"set_global_assignment -name SEED 2\r\n"
        self.assertEqual(source.count(seed), 1)
        cases = {"seed_" + str(value): source.replace(seed, seed.replace(b"SEED 2", b"SEED " + str(value).encode()))
                 for value in (0, 1, 3, 42)}
        cases.update({
            "missing_seed": source.replace(seed, b""),
            "duplicate_seed": source + seed,
            "extra_assignment": source + b"set_global_assignment -name OPTIMIZE_HOLD_TIMING OFF\r\n",
            "changed_effort": source.replace(b'FITTER_EFFORT "STANDARD FIT"', b'FITTER_EFFORT "FAST FIT"'),
            "wrong_edition": source.replace(b"Lite Edition", b"Standard Edition"),
            "changed_newlines": source.replace(b"\r\n", b"\n"),
        })
        for check, error in ((check_native_qsf, AssertionError), (build.check_reviewed_qsf, RuntimeError)):
            check(source, upstream)
            for label, changed in cases.items():
                with self.subTest(guard=check.__name__, case=label):
                    self.assertNotEqual(source, changed)
                    with self.assertRaises(error):
                        check(changed, upstream)

    def test_seed_retry_does_not_allow_native_timing_source_changes(self):
        sys.path.insert(0, str(ROOT / "llapi/tests"))
        from extract_native_routes import extract
        original_read = Path.read_bytes
        with tempfile.TemporaryDirectory() as temporary:
            destination = Path(temporary) / "routes.sv"
            extract(ROOT, destination)
            for name in ("Amstrad.sdc", "sys/sys_top.sdc", "scripts/ci/sta-worst-paths.tcl"):
                target = ROOT / name
                def changed_read(path, target=target):
                    raw = original_read(path)
                    return raw + b"\n# unreviewed timing edit\n" if path == target else raw
                with self.subTest(path=name), mock.patch.object(Path, "read_bytes", changed_read):
                    with self.assertRaisesRegex(AssertionError, "Changed fork-native file"):
                        extract(ROOT, destination)

    def test_native_workflow_requires_tools_in_simulation_and_preserves_every_gate(self):
        sys.path.insert(0, str(ROOT / "llapi/tests"))
        from extract_native_routes import check_native_workflow, NATIVE_LLAPI_TOOLS_STEP
        source = (ROOT / ".github/workflows/build.yml").read_text()
        upstream = subprocess.check_output(
            ["git", "show", UPSTREAM_SHA + ":.github/workflows/build.yml"], cwd=ROOT, text=True)
        check_native_workflow(source, upstream)
        no_tools = source.replace(NATIVE_LLAPI_TOOLS_STEP, "")
        cases = {
            "missing_tools": no_tools,
            "missing_icarus": source.replace("install -y iverilog tcl", "install -y tcl"),
            "missing_tcl": source.replace("install -y iverilog tcl", "install -y iverilog"),
            "tools_in_wrong_job": no_tools.replace("      - name: Test production-T80 policy\n",
                NATIVE_LLAPI_TOOLS_STEP + "      - name: Test production-T80 policy\n", 1),
            "removed_native_run_gate": source.replace(' --head "$head_sha" --run', ' --head "$head_sha"'),
            "removed_lint_gate": source.replace("          make -C sim lint\n", ""),
        }
        for label, changed in cases.items():
            with self.subTest(case=label):
                self.assertNotEqual(source, changed)
                with self.assertRaises(AssertionError):
                    check_native_workflow(changed, upstream)

    def test_historical_negative_control_requires_exact_fetch_and_blob_checks(self):
        sys.path.insert(0, str(ROOT / "llapi/tests"))
        from extract_native_routes import check_native_workflow, NATIVE_HISTORICAL_ENGINES_STEP
        source = (ROOT / ".github/workflows/build.yml").read_text()
        upstream = subprocess.check_output(
            ["git", "show", UPSTREAM_SHA + ":.github/workflows/build.yml"], cwd=ROOT, text=True)
        check_native_workflow(source, upstream)
        step = NATIVE_HISTORICAL_ENGINES_STEP
        no_history = source.replace(step, "")
        variants = {
            "mutable_ref": step.replace("historical_commit=d46609d066aafb6b182fd6fa504a91719500cd91", "historical_commit=master"),
            "foreign_repository": step.replace("renaudguerin/Amstrad_MiSTer.git", "MiSTer-LLAPI/GX4000_MiSTer.git"),
            "wrong_type0_blob": step.replace("169d958bedeaaf08496f92f538aae1ee878de0da", "0" * 40),
            "wrong_type1_blob": step.replace("f00866b16572f0bd468229a85a3017a8a1aa20c8", "0" * 40),
            "missing_type0_check": "\n".join(line for line in step.split("\n") if "crtc_type0_engine.v" not in line),
            "missing_type1_check": "\n".join(line for line in step.split("\n") if "crtc_type1_engine.v" not in line),
            "ignored_fetch_failure": step.replace('"$historical_commit"\n', '"$historical_commit" || true\n'),
        }
        cases = {label: source.replace(step, changed) for label, changed in variants.items()}
        cases.update({
            "missing_history": no_history,
            "fetch_after_negative_test": no_history.replace("      - name: Run B18 snapshot tests\n",
                step + "      - name: Run B18 snapshot tests\n", 1),
            "removed_production_negative_gate": source.replace('make -C sim production-t80-test GHDL="$GHDL"',
                'make -C sim crtc-t80-test GHDL="$GHDL"'),
        })
        for label, changed in cases.items():
            with self.subTest(case=label):
                self.assertNotEqual(source, changed)
                with self.assertRaises(AssertionError):
                    check_native_workflow(changed, upstream)

    def test_production_budget_is_exact_and_preserves_every_other_job_and_gate(self):
        sys.path.insert(0, str(ROOT / "llapi/tests"))
        from extract_native_routes import check_native_workflow
        source = (ROOT / ".github/workflows/build.yml").read_text()
        upstream = subprocess.check_output(
            ["git", "show", UPSTREAM_SHA + ":.github/workflows/build.yml"], cwd=ROOT, text=True)
        check_native_workflow(source, upstream)
        budget = "    timeout-minutes: 45\n    env:\n      GHDL_VERSION: 6.0.0\n"
        simulation_budget = "    timeout-minutes: 60\n"
        self.assertEqual(source.count(budget), 1)
        self.assertEqual(source.count(simulation_budget), 1)
        old_budget = source.replace(budget, budget.replace("45", "30"))
        gate_start = source.index("          # Production-T80 gate:")
        gate_end = source.index("          # End production-T80 gate.\n") + len("          # End production-T80 gate.\n")
        cases = {
            "old_budget": old_budget,
            "wrong_budget": source.replace(budget, budget.replace("45", "60")),
            "missing_budget": source.replace(budget, budget.replace("    timeout-minutes: 45\n", "")),
            "budget_in_simulation": old_budget.replace(simulation_budget, "    timeout-minutes: 45\n"),
            "changed_other_job_budget": source.replace(simulation_budget, "    timeout-minutes: 45\n"),
            "removed_production_required_gate": source[:gate_start] + source[gate_end:],
            "accepted_cancelled_production": source.replace("success:full:success|success:snapshot:success|success:none:skipped)",
                "success:full:success|success:full:cancelled|success:snapshot:success|success:none:skipped)"),
        }
        for label, changed in cases.items():
            with self.subTest(case=label):
                self.assertNotEqual(source, changed)
                with self.assertRaises(AssertionError):
                    check_native_workflow(changed, upstream)

    def test_exact_native_receipt_is_preserved(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary)/"NATIVE-VALIDATION.json"
            path.write_text(json.dumps(fixture()))
            archive = Path(temporary)/"archive/receipt.json"
            self.assertTrue(native_evidence(path, ROOT, archive)["accepted"])
            self.assertEqual(path.read_bytes(), archive.read_bytes())

    def test_failed_missing_wrong_tool_or_stale_receipts_are_rejected(self):
        good = fixture(); cases=[]
        for key,value in (("accepted", False), ("upstream_reference", "0"*40),
                          ("verilator_expected_commit", "0"*40),
                          ("verilator_version", "Verilator 5.006 old")):
            bad=deepcopy(good);bad[key]=value;cases.append(bad)
        bad=deepcopy(good);bad["commands"][0]["returncode"]=1;cases.append(bad)
        bad=deepcopy(good);bad["commands"].pop();cases.append(bad)
        bad=deepcopy(good);bad["selected_benches"].pop();cases.append(bad)
        bad=deepcopy(good);bad["sources_sha256"]["Amstrad.sv"]="0"*64;cases.append(bad)
        with tempfile.TemporaryDirectory() as temporary:
            path=Path(temporary)/"receipt.json"
            for index,bad in enumerate(cases):
                with self.subTest(case=index):
                    path.write_text(json.dumps(bad))
                    self.assertFalse(native_evidence(path,ROOT)["accepted"])
            path.unlink();self.assertFalse(native_evidence(path,ROOT)["accepted"])

    def test_native_failure_stops_before_compiler_image(self):
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary)/"source";(root/"sys").mkdir(parents=True)
            (root/"sys/sys_top.sdc").write_text("# fixture\n")
            with mock.patch.object(build,"ROOT",root), \
                 mock.patch.object(build,"preflight",return_value=["sys/sys_top.sdc"]), \
                 mock.patch.object(build,"git",return_value="0"*40), \
                 mock.patch.object(build,"latest_upstream_evidence",return_value={"accepted":True}), \
                 mock.patch.object(build,"functional_evidence",return_value={"accepted":True}), \
                 mock.patch.object(build,"native_evidence",return_value={"accepted":False,"error":"native failed"}), \
                 mock.patch.object(build,"run_command") as compiler:
                result=build.build_candidate("Amstrad",root/"reports")
            compiler.assert_not_called()
            self.assertFalse(result["native_regressions_passed"])
            self.assertFalse(result["compile_and_timing_passed"])


if __name__ == "__main__":
    unittest.main()
