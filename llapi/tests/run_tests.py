#!/usr/bin/env python3
"""GX4000 LLAPI1.2 functional review; no Quartus, full-machine or physical acceptance."""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from extract_native_routes import CANONICAL, UPSTREAM, extract
from test_guide_menu import check as check_guide


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--iverilog", default=os.environ.get("IVERILOG", "iverilog"))
    parser.add_argument("--quick", action="store_true", help="Only decoder/native routing/guards; not full functional acceptance")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[2]
    output = (args.output or Path(tempfile.mkdtemp(prefix="gx4000-llapi12-"))).resolve()
    if output.exists() and any(output.iterdir()):
        raise SystemExit("Use a new empty report directory")
    output.mkdir(parents=True, exist_ok=True)
    compiler = shutil.which(args.iverilog)
    if not compiler:
        raise SystemExit("iverilog not found; supply --iverilog or IVERILOG")
    vvp = Path(compiler).with_name("vvp")
    if not vvp.is_file():
        raise SystemExit("vvp must be next to the selected iverilog")
    rtl = ["llapi/rtl/" + name for name in ("llapi_protocol.sv", "llapi_controller_port.sv",
           "llapi_snapshot_cdc.sv", "gx4000_llapi_decode.sv", "gx4000_llapi_bridge.sv")]
    sys.path.insert(0, str(root / "llapi"))
    from build_helpers.functional import source_paths
    tracked = sorted(source_paths(root))
    sha256 = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
    hashes = {name: sha256(root / name) for name in tracked}
    results = []
    generated = output / "gx4000_native_routes.sv"
    guards = extract(root, generated)
    results.append({"case": "source_contracts", "passed": True,
                    "result": "PASS exact fork-native machine statements/files, canonical transport/mailbox, unique USER mux and four reserved manual bits"})
    guide = check_guide(root)
    results.append({"case": "guide_menu", "passed": True, "result": guide})
    print(guide, flush=True)

    def command(name, argv, timeout=240):
        result = subprocess.run(argv, cwd=root, text=True, capture_output=True, timeout=timeout)
        log = result.stdout + result.stderr
        (output / (name + ".log")).write_text(log)
        if result.returncode:
            raise RuntimeError(f"{name} exited {result.returncode}: {log[-2500:]}")
        return log.strip()

    for name, argv in (
        ("video_luma_equivalence", [sys.executable, "llapi/tests/check_video_luma.py",
                                    "--output", str(output), "--iverilog", compiler]),
        ("ascal_vcounter_equivalence", [sys.executable, "llapi/tests/check_ascal_vcounter.py"]),
    ):
        try:
            log = command(name, argv)
            if not log.startswith("PASS "):
                raise RuntimeError("The complete equivalence proof did not reach its checkpoint")
            results.append({"case": name, "passed": True, "result": log})
            print(log, flush=True)
        except Exception as exc:
            results.append({"case": name, "passed": False, "error": str(exc)})

    cases = [("decode", "tb_gx4000_decode", []), ("native_routes", "tb_gx4000_native", [])]
    if not args.quick:
        cases += [(f"mailbox_15_half{half}", "tb_snapshot_cdc",
                   ["-Ptb_snapshot_cdc.WIDTH=15", f"-Ptb_snapshot_cdc.DEST_HALF={half}"]) for half in (7, 31)]
        cases += [(f"port_ack{ack}", "tb_llapi12_port", [f"-Ptb_llapi12_port.EXTENDED_ACK={ack}"]) for ack in (0, 1)]
        cases += [(f"serial_half{half}", "tb_gx4000_serial_bridge",
                   [f"-Ptb_gx4000_serial_bridge.CORE_HALF_PS={half}"]) for half in (7813, 31001)]

    def simulate(case):
        name, top, options = case
        executable = output / (name + ".vvp")
        sources = [*rtl, f"llapi/tests/{top}.sv"]
        if top in ("tb_llapi12_port", "tb_gx4000_serial_bridge"):
            sources.append("llapi/tests/llapi_test_peer.sv")
        if top == "tb_gx4000_native":
            sources += [str(generated), "rtl/joydb.sv", "rtl/plus/plus_load_model.v",
                        "rtl/plus/plus_menu_capability_mask.v"]
        try:
            command(name + "_compile", [compiler, "-g2012", "-s", top, *options, "-o", str(executable), *sources], 60)
            log = command(name, [str(vvp), str(executable)])
            checkpoints = [line for line in log.splitlines() if line.startswith("PASS ")]
            if not checkpoints:
                raise RuntimeError("No non-vacuous PASS checkpoint")
            return {"case": name, "passed": True, "result": checkpoints[0]}
        except Exception as exc:
            return {"case": name, "passed": False, "error": str(exc)}

    with ThreadPoolExecutor(max_workers=2) as executor:
        for future in as_completed([executor.submit(simulate, case) for case in cases]):
            result = future.result()
            results.append(result)
            print(result.get("result", "FAIL " + result["case"] + ": " + result.get("error", "")), flush=True)
    try:
        log = command("cdc_inventory", ["tclsh", "llapi/tests/test_cdc_constraints.tcl", "llapi/constraints.sdc", "files.qip"], 30)
        assert log.startswith("PASS ")
        results.append({"case": "cdc_inventory", "passed": True, "result": log})
        print(log, flush=True)
    except Exception as exc:
        results.append({"case": "cdc_inventory", "passed": False, "error": str(exc)})
    if {name: sha256(root / name) for name in tracked} != hashes:
        results.append({"case": "source_immutability", "passed": False, "error": "Source changed during tests"})
    accepted = bool(results) and all(result["passed"] for result in results)
    receipt = {"schema_version": 1, "scope": "quick_decoder_and_native_routing" if args.quick else "full_functional",
               "selected_scope_passed": accepted, "accepted_for_functional_review": accepted and not args.quick,
               "checked_at": datetime.now(timezone.utc).isoformat(), "upstream_reference": UPSTREAM,
               "legacy_llapi_reference": None, "driver_version": "1.2", "default_on": True, "osd_banner": "LLAPI 1.2 - Default On", "compiler": compiler, "runtime": str(vvp),
               "driver_sha256": hashes[rtl[0]], "sources_sha256": hashes, "native_source_guards": guards,
               "tests": sorted(results, key=lambda row: row["case"]), "full_machine_simulated": False,
               "quartus_compiled": False, "rbf_generated": False, "timing_accepted": False,
               "physical_cdc_verified": False, "hardware_tested": False, "stable_accepted": False,
               "publication": "not_performed"}
    (output / "VALIDATION.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(f"{'PASS' if accepted else 'FAIL'} {len(results)} {receipt['scope']} suites/guards; {output}", flush=True)
    return 0 if accepted else 1


if __name__ == "__main__":
    raise SystemExit(main())
