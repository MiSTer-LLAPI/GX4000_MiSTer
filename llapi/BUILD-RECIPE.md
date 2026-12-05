# GX4000 fork: reviewed build contract

Source: `renaudguerin/Amstrad_MiSTer` master at
`665977e7cb7304fe68ea62bdd758af6640b48573`, retaining its native project
revision **Amstrad** and all CPC/Plus/GX4000 emulation. There is no prior
GX4000 LLAPI parent. This refresh merges all 40 commits after the previous
fork base `065d7ec13320e4a2ef0f8f8147179a0d6fa5600f`. It retains the
previous candidate `1c7d8ec49873ad02b9bd1f782fcb75c3a1d05c2e` in its merged history.
The distributable uses the dedicated **GX4000_LLAPI12**
prefix and the Enhanced experimental destination.

The single `validate-and-compile` job in `gx4000-llapi12.yml` runs on
`feature/llapi12-upstream-20261205` and `feature/llapi12-default-on` pushes.
Do not add a second dispatch when that push run exists. The inherited
`build.yml` ignores both branches for push
events; its other behavior and the public-tree workflow are preserved.
The inherited workflow still runs its complete pull-request gates. Its
simulation job explicitly installs Icarus and Tcl before the selected benches
and lint, because that selection can include the LLAPI bench. The exact
workflow guard permits only this prerequisite step, the historical-engine
fetch and measured production-T80 budget below, and the two push branch
exclusions. It rejects missing tools, moving prerequisites after their tests
or removing any native test/lint gate.
Both workflow files and the public-path policy are included in the validation
receipt's source hashes.

The production-T80 job explicitly fetches the immutable upstream commit
`d46609d066aafb6b182fd6fa504a91719500cd91` from
`https://github.com/renaudguerin/Amstrad_MiSTer.git` before running its tests.
That historical negative control is not reachable from this fork's current
branches, so a full checkout alone does not provide it. The job checks the
original Git blobs `169d958bedeaaf08496f92f538aae1ee878de0da` (type 0) and
`f00866b16572f0bd468229a85a3017a8a1aa20c8` (type 1). The upstream Makefile,
frozen engine transformations, four required B8 failure signatures and all
production-T80 benches remain unchanged. The fetch updates no checkout or
tracked source. Exact workflow guards reject a mutable ref, changed remote,
changed or omitted blob check, ignored fetch failure or missing negative gate.

The production-T80 job has a 45-minute runner budget. In
[run 47499110746, job 145609012726](https://github.com/MiSTer-LLAPI/GX4000_MiSTer/actions/runs/47499110746/job/145609012726),
the complete target list reached its last test, `ascal_field_test: PASS`, at
`2026-12-05T08:57:07.7627803Z`; `make` left at `08:57:07.7707576Z`, and the
runner cancelled the step at `08:57:07.7824839Z`. GitHub annotated the job as
exceeding its 30-minute maximum. The current-engine tests passed 14/14 and
the frozen-engine discriminator recognized all four required B8 failures;
the remaining targets completed through the final scaler test. Native
simulation and synthesis passed in that run, but its cancelled production
job correctly failed the required gate. The additional 15 minutes provide
headroom over the measured run; every target, assertion, toolchain pin and
gate remains unchanged. The exact workflow guard rejects a different budget,
applying it to another job or accepting a cancelled test job. A fresh complete
pull-request run must pass all required checks before integration.

1. Run the evidence rejection unit tests.
2. Query the selected fork's live master, rejecting unavailable or changed
   refs. The wrapper repeats that gate before and after downloading Quartus.
3. Install Icarus/Tcl and the fork's exact Verilator 5.052 source pin
   `ea338be98e1e838d3518809ce8899f85a009963c` using the unchanged installer.
4. Run `run_native.py`: require the simulator pin, run
   `sim/select_tests.py --check`, then `--base <fork SHA> --run`. This includes
   the eight native fast benches selected by the Amstrad top/video changes and the complete
   LLAPI suite. Slow full-machine benches remain explicitly outside this gate.
5. Bind both `NATIVE-VALIDATION.json` and `VALIDATION.json` to the current
   input hashes. Missing, stale, failed or incomplete receipts reject the build.
6. Require a clean committed checkout, the selected fork ancestor, the
   canonical LLAPI driver/adapter hashes, unchanged timing constraints and the
   two exact behavior-preserving video substitutions described below.
7. Use `raetro/quartus@sha256:55442b161163dc7723e3d4917ce046fcb682478365fe9320756c9a4ae7d7d4ce`.
   Require its actual version output to identify Quartus Prime **17.0.2,
   Build 602, Lite Edition** before `quartus_sh --flow compile Amstrad -c Amstrad`.
8. Preserve the original flow reports/settings before a separate
   `quartus_sta Amstrad -c Amstrad --multicorner=on --do_report_timing` run.

The LLAPI profile fields now use `status[46:45]` and `status[48:47]`;
upstream owns `status[58:56]` for Plus Display. LLAPI pages 7/8 are separate
from all six native pages. The eight-state Guide for each port uses native
constant-zero mask bits `(10,11,13)` and `(0,14,15)`; native mask bit 12 and
bits 1–9 are preserved. Bits 10/11 were reserved for ROMs but have no native
consumer at this pin. The source/menu guards and real native capability
simulation must reject any future upstream use before those bits are reused.
The full native top is byte-identical after removing the four marked LLAPI
blocks and reversing the four documented input/mask substitutions.

The QSF has two exact reviewed differences from upstream: `LAST_QUARTUS_VERSION`
from `17.0.2 Standard Edition` to `17.0.2 Lite Edition`, matching the fork's
documented compiler, and one explicit placement retry from `SEED 1` to `SEED 2`.
Every other QSF byte, including its line endings, is preserved. Both the native
source guard and compiler preflight reject another seed, an omitted or duplicate
seed, an extra setting or a compiler rewrite of any tracked file.
The native `Amstrad.sdc`, `sys/sys_top.sdc` and timing report hook are unchanged.
Their existing timing exceptions and diagnostics remain visible in evidence.

The retry follows [native PR run 47503337170](https://github.com/MiSTer-LLAPI/GX4000_MiSTer/actions/runs/47503337170),
which passed the full production-T80 and behavioral gates but failed setup
at -0.097 ns (TNS -0.190 ns) after compilation. The worst path starts at
`plus_load_model|plus_model[1]` and ends at `CRTC|vsync_mid_arm_OTERM196`;
the next endpoint is `CRTC|VSYNC_r_OTERM83_OTERM2685` at -0.093 ns.
Its 15 logic levels span snapshot hold, GateArray and native CRTC rollover
logic, with 8.963 ns of routing and 6.183 ns of cell delay. Hold, recovery,
removal and minimum-pulse-width summaries remained positive. This measured
failure remains rejected; seed 2 is a single placement trial, not a timing
waiver or a seed sweep. That placement retry left all RTL, clocks, SDCs,
toolchains and native gates unchanged, including the 45-minute production-T80 budget.

The failed run compiled synthetic PR merge
`63182948a3835514c8a7c45aa5863091699f347d`, whose generated `BUILD_ID` differs
from an earlier passing run. The normal date/commit build-ID generation is
preserved. Equal tracked RTL therefore does not imply identical generated
OSD constants or a reusable timing result. The new exact compiled source
must pass fresh native and complete multicorner acceptance before publication.

## Measured video paths and equivalent logic correction

The seed-2 PR run `47506917049`, compiling synthetic merge `90de17ff`, passed
native setup at +0.447 ns. The actual merged source `7140587f`, tree
`ef0b40af354302d79a8ad198efcf02d881076436`, was compiled independently in
[dedicated run 47514361114](https://github.com/MiSTer-LLAPI/GX4000_MiSTer/actions/runs/47514361114).
Compilation and multicorner STA both returned zero, and native/functional
regressions passed, but setup failed at -0.288 ns native and -0.406 ns across
corners. That RBF remains diagnostic and must not be distributed.

The native worst path runs from `hps_io|ioctl_index[0]`, through snapshot hold
and video presentation, into `amstrad_video_color|plus_rgb[4]`. Its 15.240 ns
data delay includes a 4.207 ns DSP luma calculation. Three unsigned 16-bit,
16-entry combinational lookups now express the exact existing weighting:
`59*(17*r4) + 177*(17*g4) + 20*(17*b4)` as `1003*r4 + 3009*g4 + 340*b4`.
The maximum sum is 65280, so no intermediate 16-bit overflow occurs. The
registered pixel, all eight monitor options, enable, blanking and sync stay
unchanged. The default table output preserves unknown arithmetic inputs.

The per-clock stdout in the original multicorner report also identifies
`ascal|o_vcpt_pre3[0]` through the increment and comparison into
`o_vcpt_pre3[4]`, at -0.011 ns hot and -0.024 ns cold. Only its predicate changes
from `count+1 >= total` to `count >= total-1`. Both operands are VHDL natural
subtype `uint12`, and their expressions use the INTEGER base range: 4096 and
-1 are valid comparison operands. The assignment's `MOD 4096`, wrap-before-VRR
priority, every enable and the pipeline body retain their original bytes.

The functional gate retains its previous 11 cases and requires two more:
32768 RGB/monitor combinations plus 45248 cycle comparisons against the
immutable original converter, and all 16777216 uint12 counter/total predicate
pairs. The converter comparison includes disabled clocks, machine/mode
switches, overlapping blank/eligibility transitions and 192 additional X/Z
probes; it does not claim exhaustive four-state coverage. Both production RTL
files and all proof inputs belong to the functional/native source inventory.
The source guard reconstructs only those two substitutions and rejects any
other native RTL byte change. The two affected native fast video benches are
also required. The inherited PR production-T80 gate retains `ascal-field-test`;
slow benches are not relabelled as having run in the dedicated fast receipt.

This correction retains seed 2, the compiler pin, every QSF byte, all clock
and SDC files, normal commit-derived BUILD_ID generation and every acceptance
threshold. The current candidate still needs fresh PR gates followed by a
fresh actual-merge dedicated build and complete original evidence.

The upstream public-path policy omitted its new native fixture header
`sim/plus/cartridge_test_image.h`; this integration permits that exact path.
The source guard restores the upstream policy byte for byte after removing
that explicit addition and the existing LLAPI additions, and rejects an
arbitrary extra simulation header.

Acceptance requires successful native and functional gates, exact compiler,
two real synthesized LLAPI engines and all integration files used in netlist,
all SDC files read successfully, and nonnegative setup/hold/recovery/removal/
minimum-pulse-width results. Multicorner requires slow/fast at -40/100 °C.
The LLAPI SDC checks 15 consumed data bits plus valid/request/ack per port:
36 unique 8 ns net bounds. It rejects missing or ambiguous register queries,
including router duplicates. These net bounds do not prove complete physical
CDC timing; that flag remains false.

Original artifacts:

- latest fork ZIP: `UPSTREAM-LATEST.json`;
- native ZIP: `NATIVE-VALIDATION.json`, pin/index/selected-test logs;
- functional ZIP: `VALIDATION.json`, original simulation logs;
- build ZIP: `BUILD.json`, original/compiled settings, compiler logs, native
  and multicorner reports, hashes and `experimental/Amstrad.rbf` when generated.

The build ZIP includes byte-exact copies of both accepted validation receipts
under `functional/VALIDATION.json` and `native/NATIVE-VALIDATION.json`.
The original Actions ZIPs and API digests are required for distribution.
No wrapper step publishes a release, changes a catalogue, or promotes this
candidate out of `_SNAC+LLAPI Enhanced/_Experimental`.
