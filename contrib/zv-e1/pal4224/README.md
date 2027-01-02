# ZV-E1 (fw 2.02): the 4224 × 2816 state on a PAL camera, and the tools that found its bugs

What this folder is: the generators and checks behind the `..._pal25` launchers and the `N16` / `A5` / `B5` libraries. The pinned binaries themselves are in
`windows/tools/camera_tests/CT6_memory_read_check/helper_zv/`; everything here regenerates their headers from the firmware and from your own read-only dump.
Tested on one PAL ZV-E1 (2026-11-28 / 29): clean 4224 × 2816 clips at 25p in all four SteadyShot settings. Independent NTSC observations are below.

| File | What it does |
|---|---|
| `build_pal25_4224.py` | The 4224 sensor step for drive mode `0x820` (a PAL camera's 4K 25p): the PAL 25p design's cells (`../pal25`) plus the two 4224 picture records, and the stored record of the 50 Hz table from the camera's own calculator in Unicorn. Checks itself against the shipped PAL 25p design and a real PAL camera's record. Gives `Q5` / `Q6` |
| `build_active.py pal\|ntsc` | The same sensor step for the normal 4K mode **and** its SteadyShot Active mode (`0x820` + `0x2820`, `0x8c0` + `0x28c0`): the Active mode's table rows are the normal mode's rows (timing and geometry apart), so it gets the same cells one row further and its own stored record. Gives `A5` / `A6` (PAL) and `B5` / `B6` (NTSC) |
| `make_dmm_variants.py` | The output-planes variants derived from `D16` (`dmm7slot_zv_v1`): `E16`, `F16`, `G16` failed on a camera, `N16` (`v5`) is the one in use |
| `verify_libs.py` | Runs the pinned write libraries in Unicorn on a model of the camera's RAM (cpapp-b.bin plus your own dumps) and checks: apply, re-apply, put back bit for bit, refusal on the wrong camera and on a one-byte difference at every site, undo after a failed write at every write index, half-applied states, and (planes) the layout geometry |
| `install_pal25_default.py` | Verifies the contributed PAL default design (`contrib/zv-e1/pal25`, `ogsq_zv_pal25_v1`) against `cpapp-b.bin`, a real PAL camera's stored record and its own header, then installs it as the kit's sensor step `P5` / `P6` (the PAL counterpart of `L5` / `L6`) |
| `rebuild_libs.py` | Rebuilds every library of this work (and `H5` / `H6` / `D16` / `D17` of the published kit as a control) from the committed sources with `ziglang==0.13.0` and compares each with its pinned SHA-256: 23 of 23 rebuild byte for byte |
| `check_clip_bands.py` | Decodes every frame of a clip and reports a noisy band of rows. A header saying 4224 × 2816 does not show it |

Needs: `pip install unicorn av numpy ziglang==0.13.0`, the 2.02 update's `libsencore.so` for `rebuild_libs.py` (`ZVE1_SENCORE`), the unpacked 2.02 firmware (`cpapp-b.bin`, sha256 `8e1ee4c4...`; from Sony's 2.02 update with `fwtool.py`'s `a7iv` branch), and a read-only
`dump_info` of your camera (and the `dumpo` library's dump, taken in stills mode at stock, for the memory-manager table). `verify_libs.py` names the dump folders it expects.

SteadyShot Active: `A5` / `B5` patch both the normal mode and its Active mode so that every setting is covered. The PAL contrib's notes say Active uses `0x2820`; the camera's core log in the dumps taken here read `0x820` in all four settings, so which mode Active really runs in was not confirmed, and Active with only the normal-mode step (`Q5`) was not tried. The clips are clean in all four settings with `A5`.

## What the camera did, and why (issue #13)

| Planes step | On the camera | What `verify_libs.py` shows |
|---|---|---|
| `D16` (the kit as first published) | black picture the moment Movie mode starts | the HD layout is 884,736 bytes over its parent block |
| `E16` (no HD word) | live; **one frame in nine** with rows 2662 to 2815 garbage | the HD layout's plane sits 14,057,472 bytes from its block's end, but the picture needs 14,868,480 |
| `F16` (HD plane out of the pool) | the camera restarts when recording starts | only 7 planes; the ring needs 8 |
| `G16` (HD plane enlarged to what its block holds) | same band as `E16` | the declared size never mattered: the plane is written from its start address |
| `N16` (a never-used slot in front of the HD plane becomes an 8 KB spacer) | **0 bad frames in 3,100+** (six clips) | 8 usable planes, 17.4 MB of room |

The band starts at row 2662.4: 14,057,472 bytes at 5,280 bytes per row (1.25 bytes per pixel × 4224).

## NTSC field reports

These are observations on individual cameras and clips at 23.976p.

| Recording format | Observed result |
|---|---|
| XAVC S 4K (AVC), SteadyShot Off | Recorded 4224 × 2816, 4:2:2 10-bit at 299.8 Mbps. The tester played it on a computer. A subsequent 30p attempt crashed the camera. [Tester's report](https://github.com/ArcaneLantern/zve1-open-gate-test/issues/13#issuecomment-7257648416) |
| XAVC HS 4K (HEVC), ZV-E1 2.02 | C6748 decoded 408 frames at 4224 × 2816, 4:2:2 10-bit, with an average video bitrate of approximately 300 Mbps. The sidecar reports 3840 × 2160. Gyroflow 1.7.1 read the MP4 and produced a trajectory for all 408 frames. The exact activator revision was not recorded. [Tester's report](https://github.com/ArcaneLantern/zve1-open-gate-test/issues/13#issuecomment-7376395555) |
| XAVC S-I 4K (AVC Intra), ZV-E1 2.02 | C6749 declared 4224 × 2816 in the MP4 header and contained zero samples. The state immediately before recording was not independently verified. [Tester's report](https://github.com/ArcaneLantern/zve1-open-gate-test/issues/14#issuecomment-7376402970) |

## Limits

The PAL validation above covers 25p. The NTSC field reports do not establish which SteadyShot options beyond Off work or whether long recordings are stable. Do not play the clips on the camera (it hung once).
Shoot 4K only. The longest take tried was 60 s.
