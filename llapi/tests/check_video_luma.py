#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Compare the production converter with the immutable original caller RTL."""
import argparse
import hashlib
from pathlib import Path
import shutil
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from build_helpers.latest_upstream import UPSTREAM_SHA
from build_helpers.native import reviewed_color_source


def verify(root, output, compiler):
    upstream = subprocess.check_output(
        ["git", "show", UPSTREAM_SHA + ":rtl/amstrad_video_color.sv"], cwd=root)
    if (root / "rtl/amstrad_video_color.sv").read_bytes() != reviewed_color_source(upstream):
        raise ValueError("The converter differs beyond the exact reviewed combinational substitution")
    original_name = b"module amstrad_video_color ("
    if upstream.count(original_name) != 1:
        raise ValueError("The immutable reference module identity changed")
    reference = output / "amstrad_video_color_reference.sv"
    reference.write_bytes(upstream.replace(original_name, b"module amstrad_video_color_reference (", 1))
    executable = output / "video_luma_equivalence.vvp"
    compiler = Path(shutil.which(compiler) or compiler).resolve()
    commands = (
        ("video_luma_compile", [str(compiler), "-g2012", "-s", "tb_video_luma_equivalence",
          "-o", str(executable), "rtl/amstrad_video_color.sv", "rtl/color_mix.sv",
          str(reference), "llapi/tests/tb_video_luma_equivalence.sv"]),
        ("video_luma_compare", [str(compiler.with_name("vvp")), str(executable)]),
    )
    for name, command in commands:
        result = subprocess.run(command, cwd=root, text=True, capture_output=True, timeout=120)
        log = result.stdout + result.stderr
        (output / (name + ".log")).write_text(log)
        if result.returncode:
            raise RuntimeError(f"{name} exited {result.returncode}: {log[-2500:]}")
    if not log.startswith("PASS native video luma equivalence:"):
        raise RuntimeError("The exhaustive comparison did not reach its final checkpoint")
    return log.strip() + "; immutable reference sha256=" + hashlib.sha256(upstream).hexdigest()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--iverilog", default="iverilog")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    print(verify(Path(__file__).resolve().parents[2], args.output.resolve(), args.iverilog))
