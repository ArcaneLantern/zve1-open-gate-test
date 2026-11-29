# XAVC S-I 4K at 3840 x 2560 (steps I19 / I20, opt-in `--si`), ZV-E1 2.02

Ported from the FX3 kit's step of the same name (`ogfilesi2560_fx3_v1`), which recorded 3840 x 2560 XAVC S-I on an NTSC and a PAL FX3.

**Tested on one ZV-E1 (firmware 2.02, 2026-11-29 / 30), on PAL and on NTSC.** The step was applied with the default open-gate state (`applypal25 --si` on PAL, `apply --si` on NTSC; every step DONE, no restart) and a clip was recorded in XAVC S-I 4K:

| | PAL | NTSC |
|---|---|---|
| frame rate | 25p | 23.98p |
| stream | H.264 High 4:2:2 Intra, 3840 x 2560, 10-bit | the same |
| frames | 300 of 300 decoded, 0 errors, all keyframes | 288 of 288 decoded, 0 errors, all keyframes |
| bit rate | 237 Mbps | 226 Mbps |

A frame of the PAL clip was looked at: the full 3:2 picture, no black band. Sony's XML beside the file still says 3840 x 2160 16:9, as for the other states.

**Card.** The camera asks a V90 card for XAVC S-I 4K. The tests used a V60 card and the camera's card-speed check taken off by a separate step that is not part of this change, so the step itself was **not** tested with a V90 card and the camera's own card gate untouched. Nothing else is known about slower cards. Do not use S-I at 50p or 60p: on a PAL FX3 it froze the camera.

What it changes (data only, memory only): 1 two-byte height in libmpr.so (the encoder request for XAVC S-I 4K, `g_videoParamComb` row 9, 0x2b2dd6) and 16 words in av-cam.bin
(the four S-I descriptors #113 / #114 / #116 / #117, 25p and 23.98p at the 250M / 240M classes, and their four profiles). Bit rate and the level byte are left alone. The sites do not overlap `M19`;
the MP4 header height of the S-I case is the instruction `M19` already changes (0x207d8c), so with `M19` the headers say 3840 x 2560. Use it with `--si` on `apply`, `applypal25`, `realrows`
or `realrowspal25` (and their put back); the put back runs `I20` before `M20`.

Checks done offline (no camera): the design builder asserts every site against the 2.02 files; the FX3's tables (comb rows 0-12, unit-type table, 6 profiles) are byte-equal to the ZV-E1's;
the encoder's descriptor matcher (0x220e84) and memory function (0x218e1c) were run in emulation for the changed requests and every other AVC / HEVC / S-I request (13 checks pass);
the MP4 writer gives 3840 x 2560 for the S-I case with `M19`; the two libraries run in a simulated camera process (apply, re-apply, put back, order against M19 / M20, refusals; 19 checks pass).

Open points: the ZV-E1's encoder firmware (`vcd_firmware_imola2.bin`) differs from the FX3's, so the FX3's offline buffer-size check does not carry over; that S-I 24p / 25p uses the same sensor mode as the patched
HS / S modes and that 4:2:2 10-bit works at 2560 rows are not proven; the stream still says Level 5.1 (the FX3's files with the same setting decoded fine). The card gate is unchanged (an SDXC V90 card).
Never use S-I at 50p / 60p with the step applied (it froze a PAL FX3). Not offered in the 4224 x 2816 states.
