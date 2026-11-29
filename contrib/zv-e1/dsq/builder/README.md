# Design builder and emulators for the De-Squeeze Display menu step

Adapted from the A7C II kit's public builder (ArcaneLantern/a7cii-open-gate-test, `windows/tools/modding/dsqmenu_c2/`).

- `python zv_build_dsqmenu_pp.py --build zve1_202` builds the block and writes `dsqmenu_zv_v1.json` and the pool header; its 243 emulated cases and the static scan (no address of Sony's commit, apply or setter, and positive controls that must be found) run as part of it (`builder_run.txt`).
- `python zv_emu_dsq_menu.py design:dsqmenu_zv_v1` runs Sony's own menu code from the 2.02 `appFw.so` with the design applied (`design_state_run.txt`: 18 of 18).
- `helper/gen_pb_zv.py dsqmenu_zv_v1` writes `helper/expected_pb_dsqmenu_zv_v1.h` from the design; `helper/build.sh PYTHON_WITH_ZIGLANG readcheck.c` builds the libraries `d36` / `d37` / `d38` with the kit's flags.
- `emu_pb_zv.py DESIGN LIB36 LIB37 LIB38 APPFW MAPS` runs the real libraries in Unicorn against a model of the camera's process: 44 checks (`evidence/helper_emulation_run.txt`).

Python 3.9+, ziglang 0.13, capstone, unicorn and pyelftools are needed. Inputs not shipped here: the unpacked ZV-E1 2.02 firmware (`appFw.so`, `libObj.so`, `cpapp-b.bin`) and the A7C II kit's builder files. The camera-side libraries rebuild byte for byte from the kit's `helper/readcheck.c`.
