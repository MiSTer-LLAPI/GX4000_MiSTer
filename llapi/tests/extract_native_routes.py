#!/usr/bin/env python3
"""Require exact fork-native sources and extract the production input routing."""
import hashlib
from pathlib import Path
import re
import runpy
import subprocess
import json
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from build_helpers.native import reviewed_ascal_source, reviewed_color_source, reviewed_logic_manifest

UPSTREAM = "665977e7cb7304fe68ea62bdd758af6640b48573"
CANONICAL = {
    "llapi/rtl/llapi_protocol.sv": "e25b23648bab350b452ddf95bc0c02bc0d53407a7751d3ca95de125f6c5de88a",
    "llapi/rtl/llapi_controller_port.sv": "c049811ae75104598d4872e109aef84447cbd41024aec600795968194fb48e75",
    "llapi/rtl/llapi_snapshot_cdc.sv": "8ea0b26b738940fc15382c4b032257bb2400003644f874b7f04abd80d9361c27",
    "llapi/tests/llapi_test_peer.sv": "dd01fb3c54b78aad27de09fd83f7cfb5fc7376b4eb82b10fd5522eb0b5ce6b77",
    "llapi/tests/tb_llapi12_port.sv": "38e551c7ba626255b8b1b6797834e6a1ba77f9195f83fc6b1127515854692eb3",
    "llapi/tests/tb_snapshot_cdc.sv": "f547391f5883f95b42caaf0000e8dbe13985e61d07c87cc2c96feba890656400",
}
NATIVE_LLAPI_TOOLS_STEP = """      - name: Install LLAPI verification tools
        run: |
          sudo apt-get update -qq
          sudo apt-get install -y iverilog tcl

"""
NATIVE_HISTORICAL_ENGINES_STEP = """      - name: Fetch pinned historical CRTC engines
        shell: bash
        run: |
          set -euo pipefail
          historical_commit=d46609d066aafb6b182fd6fa504a91719500cd91
          git fetch --no-tags https://github.com/renaudguerin/Amstrad_MiSTer.git "$historical_commit"
          test "$(git rev-parse "$historical_commit:rtl/crtc_type0_engine.v")" = 169d958bedeaaf08496f92f538aae1ee878de0da
          test "$(git rev-parse "$historical_commit:rtl/crtc_type1_engine.v")" = f00866b16572f0bd468229a85a3017a8a1aa20c8

"""


def check_native_workflow(source, upstream):
    # Keep every native gate and job intact. The only adaptations are the
    # reviewed branch exclusions and real prerequisites for the LLAPI bench
    # selected by the native simulation job, plus the immutable historical
    # engines already required by the unchanged production-T80 discriminator
    # and its measured 45-minute runner budget. No other job budget changes.
    push = "  push:\n    paths-ignore:"
    replacement = "  push:\n    # These reviewed LLAPI branches have their own pinned compiler/evidence workflow.\n    branches-ignore: [feature/llapi12-default-on, feature/llapi12-upstream-20261205]\n    paths-ignore:"
    tests = "      - name: Run selected behavioral tests and lint\n"
    historical_checkout = """          # crtc-t80-old-test extracts pre-B8 engines with git show.
          fetch-depth: 0
          persist-credentials: false

"""
    production_budget = """    runs-on: ubuntu-24.04
    timeout-minutes: 30
    env:
      GHDL_VERSION: 6.0.0
"""
    assert upstream.count(push) == 1 and upstream.count(tests) == 1 and upstream.count(historical_checkout) == 1
    assert upstream.count(production_budget) == 1
    expected = upstream.replace(push, replacement, 1).replace(
        tests, NATIVE_LLAPI_TOOLS_STEP + tests, 1).replace(
        historical_checkout, historical_checkout + NATIVE_HISTORICAL_ENGINES_STEP, 1).replace(
        production_budget, production_budget.replace("timeout-minutes: 30", "timeout-minutes: 45"), 1)
    assert source == expected, "Native workflow differs beyond exact branch exclusions, simulation tools, pinned historical engines and production test budget"


def original(root, name):
    return subprocess.check_output(["git", "show", UPSTREAM + ":" + name], cwd=root)


def check_native_qsf(source, upstream):
    edits = (
        (b'LAST_QUARTUS_VERSION "17.0.2 Standard Edition"', b'LAST_QUARTUS_VERSION "17.0.2 Lite Edition"'),
        (b'set_global_assignment -name SEED 1\r\n', b'set_global_assignment -name SEED 2\r\n'),
    )
    for before, after in edits:
        assert upstream.count(before) == 1, "The pinned upstream QSF declaration or seed changed"
        upstream = upstream.replace(before, after, 1)
    assert source == upstream, "Native QSF differs beyond the exact Lite declaration and single SEED 1-to-2 retry"


def extract(root, destination):
    root = Path(root)
    source = (root / "Amstrad.sv").read_text()
    restored = source
    for name in ("banner", "menu", "declarations", "bridge"):
        restored, count = re.subn(r"^[ \t]*// LLAPI12 BEGIN " + name +
            r"\n.*?^[ \t]*// LLAPI12 END " + name + r"\n", "", restored, flags=re.M | re.S)
        assert count == 1, name
    replacements = {
        "assign USER_OUT = llapi_selected ? llapi_user_out : 7'h7f;": "assign USER_OUT = '1;",
        ".joystick_0(joy1_host)": ".joystick_0(joy1_usb)",
        ".joystick_1(joy2_host)": ".joystick_1(joy2_usb)",
        ".status_menumask(native_status_menumask)": ".status_menumask(status_menumask)",
    }
    for old, new in replacements.items():
        assert restored.count(old) == 1, old
        restored = restored.replace(old, new)
    upstream_top = original(root, "Amstrad.sv")
    assert restored.encode() == upstream_top, "A native machine/video/keyboard/snapshot statement changed"
    assert (root / "files.qip").read_bytes().startswith(original(root, "files.qip"))
    check_native_qsf((root / "Amstrad.qsf").read_bytes(), original(root, "Amstrad.qsf"))
    check_native_workflow((root / ".github/workflows/build.yml").read_text(),
                          original(root, ".github/workflows/build.yml").decode())
    assert (root / "sim/TESTS.md").read_bytes().startswith(original(root, "sim/TESTS.md"))
    reviewed_logic_manifest(json.loads((root / "llapi/UPSTREAM.json").read_text()))
    reviewed_native = {}
    for name, transform in (("rtl/amstrad_video_color.sv", reviewed_color_source),
                            ("sys/ascal.vhd", reviewed_ascal_source)):
        native_before = original(root, name)
        native_after = (root / name).read_bytes()
        assert native_after == transform(native_before), "Changed native RTL beyond the exact reviewed substitution: " + name
        reviewed_native[name] = {"upstream_sha256": hashlib.sha256(native_before).hexdigest(),
                                 "reviewed_sha256": hashlib.sha256(native_after).hexdigest()}
    # The new port is an intentional public addition. Apart from its explicit
    # file list and workflow, preserve the upstream publication policy exactly.
    policy_path = root / "scripts/ci/check-public-tree.py"
    policy_source = policy_path.read_text()
    restored_policy, count = re.subn(r"^# LLAPI12 BEGIN public paths\n.*?^# LLAPI12 END public paths\n",
                                    "", policy_source, flags=re.M | re.S)
    assert count == 1
    workflow_line = '    ".github/workflows/gx4000-llapi12.yml",\n'
    assert restored_policy.count(workflow_line) == 1
    restored_policy = restored_policy.replace(workflow_line, "").replace(" | PUBLIC_LLAPI | PUBLIC_SIM_HEADERS:", ":")
    assert restored_policy.encode() == original(root, "scripts/ci/check-public-tree.py")
    policy = runpy.run_path(str(policy_path))
    public_paths = set(subprocess.check_output(["git", "ls-files", "llapi"], cwd=root).decode().splitlines())
    assert policy["PUBLIC_LLAPI"] == public_paths
    assert policy["PUBLIC_SIM_HEADERS"] == {"sim/plus/cartridge_test_image.h"}
    assert policy["allowed"]("sim/plus/cartridge_test_image.h")
    assert all(policy["allowed"](name) for name in public_paths)
    for private in ("llapi/PRIVATE.md", "llapi/reports/BUILD.json", "llapi/tests/unreviewed.py",
                    "llapi/extra.rbf", "local/dev/AGENTS.md", "sim/plus/unreviewed.h"):
        assert not policy["allowed"](private), private
    # Compare Git blob objects locally, without downloading historical RBFs.
    rows = subprocess.check_output(["git", "ls-tree", "-r", "--format=%(objectname)\t%(path)", UPSTREAM], cwd=root).decode().splitlines()
    compared = []
    exceptions = {"Amstrad.sv", "Amstrad.qsf", "files.qip", ".github/workflows/build.yml", "sim/TESTS.md", "scripts/ci/check-public-tree.py"}
    exceptions.update(reviewed_native)
    for row in rows:
        digest, name = row.split("\t", 1)
        if name in exceptions or name.lower().endswith(".rbf"):
            continue
        raw = (root / name).read_bytes()
        actual = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
        assert actual == digest, "Changed fork-native file: " + name
        compared.append(name)
    for name, digest in CANONICAL.items():
        assert hashlib.sha256((root / name).read_bytes()).hexdigest() == digest, name
    # These status fields are absent from all native consumers; the native
    # publisher copies status[63:35], including the manual port choices.
    native_without_comments = re.sub(r"//[^\n]*|/\*.*?\*/", "", restored, flags=re.S)
    for selection in re.findall(r"\bstatus\[([^]]+)\]", native_without_comments):
        bits = [int(x) for x in selection.split(":")]
        assert not set(range(min(bits), max(bits)+1)) & set(range(45, 49)), selection
    assert "status[63:35]" in (root / "rtl/plus/plus_load_model.v").read_text()
    native_mask = (root / "rtl/plus/plus_menu_capability_mask.v").read_text()
    assert re.search(r"assign status_menumask = \{3'b0,\s*classic_requested,\s*2'b0,", native_mask)
    assert re.search(r"en270p,\s*1'b0\};", native_mask)
    assert source.count("assign USER_OUT") == 1
    assert "LLAPI 1.2 - Default On" in source
    assert ".reset(RESET | ~locked | reset_apply)" in source and ".clk_50(CLK_50M)" in source

    native = source[source.index("wire  [1:0] snac_player"):source.index("wire [63:0] load_status_in;")]
    emitted = '''// Generated verbatim from the production top's routing statements.
module gx4000_native_routes (
    input wire [63:0] status,
    input wire [6:0] USER_IN,llapi_user_out,joy1_usb,joy2_usb,amouse_dout,
    input wire OSD_STATUS,
    input wire [5:0] llapi_guide_state,
    input wire [15:0] native_status_menumask,
    output wire [6:0] USER_OUT,game1,game2,
    output wire [15:0] status_menumask,
    output wire [1:0] profile0,profile1
);
'''
    emitted += native
    for label in ("llapi_profile_0", "llapi_profile_1", "llapi_selected"):
        match = re.search(r"^wire[^\n]*\b" + label + r"\s*=.*?;", source, re.M | re.S)
        assert match, label
        emitted += match.group() + "\n"
    for label in ("USER_OUT", "status_menumask"):
        match = re.search(r"^assign " + label + r"\s*=.*?;", source, re.M | re.S)
        assert match, label
        emitted += match.group() + "\n"
    for label, output in (("joy1", "game1"), ("joy2", "game2")):
        values = re.findall(r"\." + label + r"\(([^\n]*)\)", source)
        assert len(values) == 1
        emitted += f"assign {output} = {values[0]};\n"
    emitted += "assign profile0=llapi_profile_0;\nassign profile1=llapi_profile_1;\nendmodule\n"
    destination.write_text(emitted)
    return {"upstream": UPSTREAM, "native_files_compared": compared,
            "reviewed_native_rtl": reviewed_native,
            "upstream_top_sha256": hashlib.sha256(upstream_top).hexdigest(),
            "generated_sha256": hashlib.sha256(emitted.encode()).hexdigest()}
