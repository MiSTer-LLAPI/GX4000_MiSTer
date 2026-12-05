#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Run the upstream AGENTS.md selection and retain its exact native gate evidence."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "llapi"))
from build_helpers.functional import source_paths
from build_helpers.latest_upstream import UPSTREAM_SHA
from build_helpers.native import REQUIRED_BENCHES, VERILATOR_COMMIT, VERILATOR_VERSION


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--functional-output", type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    if output.exists() and any(output.iterdir()):
        raise SystemExit("Use a new empty evidence directory")
    output.mkdir(parents=True, exist_ok=True)
    paths = sorted(source_paths(ROOT))
    hashes = {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest() for name in paths}
    report = {"schema_version": 1, "accepted": False, "upstream_reference": UPSTREAM_SHA,
              "verilator_expected_commit": VERILATOR_COMMIT, "commands": [],
              "sources_sha256": hashes, "selected_benches": [],
              "started_at": datetime.now(timezone.utc).isoformat(), "hardware_tested": False}
    environment = dict(os.environ, LLAPI_TEST_OUTPUT=str(args.functional_output.resolve()))

    def invoke(case, command, timeout):
        record = {"case": case, "command": command, "returncode": None, "log": case + ".log"}
        report["commands"].append(record)
        print(case + ": started", flush=True)
        try:
            process = subprocess.Popen(command, cwd=ROOT, env=environment,
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, start_new_session=True)
            try:
                raw, _ = process.communicate(timeout=timeout)
                record["returncode"] = process.returncode
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGTERM)
                try:
                    raw, _ = process.communicate(timeout=15)
                except subprocess.TimeoutExpired:
                    os.killpg(process.pid, signal.SIGKILL)
                    raw, _ = process.communicate()
                raw += "\nNative regression command exceeded its timeout.\n"
        except OSError as exc:
            raw = str(exc) + "\n"
        (output / record["log"]).write_text(raw)
        record["sha256"] = hashlib.sha256(raw.encode()).hexdigest()
        print(case + ": returncode=" + str(record["returncode"]), flush=True)
        if record["returncode"] != 0:
            raise RuntimeError(case + " failed; see " + record["log"])
        return raw

    try:
        version = invoke("version_check", ["verilator", "--version"], 30).strip()
        report["verilator_version"] = version
        if not version.startswith("Verilator " + VERILATOR_VERSION + " "):
            raise RuntimeError("The fork requires its pinned Verilator " + VERILATOR_VERSION)
        invoke("pin_check", ["bash", "scripts/ci/install-verilator.sh", "--check"], 30)
        invoke("index_check", [sys.executable, "sim/select_tests.py", "--check"], 60)
        selected = invoke("selected_tests", [sys.executable, "sim/select_tests.py", "--base", UPSTREAM_SHA, "--run"], 3600)
        active = False
        for line in selected.splitlines():
            if line == "Selected:":
                active = True
            elif line.startswith("Relevant slow benches"):
                active = False
            elif active:
                match = re.match(r"\s+(\S+)\s+(\S+)\s+", line)
                if match:
                    report["selected_benches"].append(" ".join(match.groups()))
        if not REQUIRED_BENCHES <= set(report["selected_benches"]):
            raise RuntimeError("The fork-native selection omitted a required bench")
        if hashes != {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest() for name in paths}:
            raise RuntimeError("Source changed during native regressions")
        report["accepted"] = True
    except RuntimeError as exc:
        report["error"] = str(exc)
    finally:
        report["finished_at"] = datetime.now(timezone.utc).isoformat()
        (output / "NATIVE-VALIDATION.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({key: report.get(key) for key in ("accepted", "selected_benches", "error")}), flush=True)
    return 0 if report["accepted"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
