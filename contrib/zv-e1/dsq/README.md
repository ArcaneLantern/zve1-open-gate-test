# De-Squeeze Display as a menu item (ZV-E1, firmware 2.02)

An optional step. It adds the item **De-Squeeze Display** to *Display Option*, in the stills and the movie menu, with nine ratio choices, and it can be put on a custom key.
It is a port of the A7C II design `dsqmenu_c2_v1` (ArcaneLantern/a7cii-open-gate-test), which in turn comes from the A7 IV's `dsqmenu_v7`.
Everything is in memory only; a cold boot (battery out for 10 seconds) returns the camera to stock.

## Use
- `dsqmenu_apply` / `dsqmenu_putback` (macOS `.command`, Windows `.cmd`), or `zv_apply.py dsqmenu` / `dsqmenu-putback`, or the desktop window.
- **Apply an open-gate state first.** The movie lines of the item need the screen step `S16`; without it only the stills lines work.
- Choices: 3:2, 2:1, 2.25:1, 2.39:1, 2.55:1 and, for a lens turned 90 degrees, 1.33x, 1.5x, 1.6x, 1.7x (vertical). They change the preview.
- Custom key: MENU > Setup > custom keys (stills or movie), any key, group *Display Option*. After a cold boot the key stays assigned but does nothing until you apply again.
- The step has its own read-only check (`d36`, run first in the same session): it writes nothing unless every guard and every site is as in the 2.02 file. The kit's generic check is not used for this step because it does not know the applied open-gate states.

## What is different from the A7C II
- **Sony's own De-Squeeze setting is never touched.** The A7C II block calls Sony's commit to turn that setting off. On the ZV-E1 2.02 the commit reaches an unresolved import (`set_de_squeeze_disp`), so this block only reads Sony's getter and never calls Sony's commit, apply or setter. That setting is hidden on this body and normally Off. A static scan in the builder refuses a block that contains any of those addresses, and a test in `tests/` checks the shipped block.
- ZV-E1 values (all derived from the firmware file): class column 13, option row text and help ids at +0x04 / +0x0c, the *Display Option* group of the custom-key table, key screen `0xc5`, product index 19, custom-key tab count 6, two frame-entry tables in the coprocessor.

## What was checked
- **Offline:** the block (4,296 bytes of code, 5,960 with its rows): 243 emulated cases. Sony's own menu code run in an emulator on the 2.02 `appFw.so`: 19 of 19 checks for the stock and planned states and 18 of 18 with the design applied (movie and stills). The three helper libraries (`d36` check, `d37` apply, `d38` put back, built from the kit's unchanged `readcheck.c`) run in Unicorn against a model of the camera's process (real `appFw.so`, real `/proc/self/maps`): 44 checks, including every write failing, cut short or not landing (rolled back), and every guard, site, pointer and tree value mutated one at a time (refused, nothing written). The kit's self-tests and `tests/test_dsqmenu_step.py` pass.
- **On a camera (one ZV-E1, firmware 2.02, 2026-11-29 / 30):** on PAL after `applypal25`, and again on NTSC after `apply`: the read-only check said READY (every guard and site as in the file); the apply was DONE without a restart; Display Option showed all nine choices in stills and in movie, they reframed the preview, and the item worked on a custom key. The put back was DONE: the item was gone, the custom key did nothing, nothing froze, and the step's own check read stock again (all 12 label slots back to the file's text ids).

## Not tested
- Windows launchers; other firmware versions; other cameras.
- Clips recorded with a ratio selected (only the preview was looked at).
- Sony's own De-Squeeze setting switched on (it is hidden on this body).

## Files
- `builder/`: the design builder and its emulators (`zv_build_dsqmenu_pp.py`, `zve1_202_builds.py`, `zv_menu.c`, `zv_emu_dsq_menu.py`), `helper/` (the header generator, `build.sh`, the generated header) and `emu_pb_zv.py` (the helper emulation), with the runs in `evidence/` and the run logs. They need the unpacked 2.02 firmware and the A7C II kit's builder files, which are not shipped here; the kit steps themselves need neither.
- `fwlib.py`: a small ELF / menu-table reader used by the builder.
- The design `windows/tools/modding/designs/dsqmenu_zv_v1.json`, the header `helper/expected_pb_dsqmenu_zv_v1.h` and the libraries `helper_zv/libJit_zv_d36.so` / `d37` / `d38` of the kit.
