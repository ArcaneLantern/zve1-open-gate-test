# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Arcane Lantern <https://github.com/ArcaneLantern>
# Copyright (C) 2026 Maximapple (contributor; see NOTICE)
"""Generate ceiui_zv_v1.json and expected_cu_ceiui_zv_v1.h from ZV-E1 2.02 appFw.so.

Adds optional Cine EI UI enhancements (OFFLINE-EMULATED ONLY — not yet tested on physical hardware):
  - Main 1 Base ISO and ISO/Exposure Index dashboard tile pointers (0x59babf8, 0x59bb970 -> 0x3bb06d0)
  - Main 1 tile rects/IDs (0x5855040, 0x58487a0) and slot enables (0x5469c9c, 0x54b0a64)
  - Control Wheel Right shortcut cave in dead .rela.dyn (0x17d5000..0x17d50d8, 54 insns / 216 B)
    hooked from appFw+0x1f7c718 (bl 0x1910cd8 -> bl 0x17d5000):
      * Cine EI (mode 2): Wheel Right -> Switch Base ISO (0x021600a5 / 0x021600a6)
      * Cine EI Quick (mode 3): Wheel Right -> Exposure Index (0x021a0058 / 0x021a0059)
      * Release event (0x0201000b) -> swallowed as 0x20000001
  - Runtime initial EI index normalization on apply (0x7e4b1a0: 0xd -> 7, 0x7e4b1d8: 0x19 -> 0x13)

Note: shares hook site 0x1f7c718 with button-hooked shutterangle3; do not stack with shutterangle3.

Usage:
  python gen_ceiui_zv.py /path/to/appFw.so OUT_DIR
"""
import hashlib
import json
import struct
import sys
from pathlib import Path
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

ZV_SHA = "88146fa5f5844b45de9f20ab5f1750aa6e821e10658af37f88ce7d4d76a833f8"
DESIGN = "ceiui_zv_v1"
CAVE_VA = 0x17D5000
CAVE_SIZE = 216  # 54 words = 9 * 24-byte ABS64 .rela.dyn records
HOOK_VA = 0x1F7C718
HOOK_ORIG_TARGET = 0x1910CD8
HOOK_OLD_WORD = 0x97E65170
PTR1_VA, PTR1_OLD, PTR1_NEW = 0x59BABF8, 0x3BAF068, 0x3BB06D0
PTR2_VA, PTR2_OLD, PTR2_NEW = 0x59BB970, 0x3BB6260, 0x3BB06D0
TBL1_VA, TBL2_VA = 0x5855040, 0x58487A0
SLOT1_VA, SLOT1_NEW = 0x5469C9C, 0x0000000700000001
SLOT2_VA, SLOT2_NEW = 0x54B0A64, 0x0000000800000001
EI_IDX_LOW_VA, EI_IDX_HIGH_VA = 0x7E4B1A0, 0x7E4B1D8

# Disjointness check against known .rela.dyn caves in appFw.so
TAKEN = {
    "shutter-angle": (0x17D2000, 0x17D2C00),
    "bkclamp3": (0x17D3E00, 0x17D3EC0),
    "cineei2": (0x17D4000, 0x17D4170),
    "lcdcycle": (0x17D6000, 0x17D65B4),
}

# Verified 54-word position-independent ARM64 Control Wheel Right cave for appFw+0x17d5000
CAVE_WORDS = [
    0xB9400029,  # ldr  w9, [x1]
    0x5280012B,  # mov  w11, #9
    0x72A0402B,  # movk w11, #0x201, lsl #16      ; 0x02010009 (Wheel Right press)
    0x4B0B012A,  # sub  w10, w9, w11
    0x7100095F,  # cmp  w10, #2
    0x54000608,  # b.hi #0x17d50d4
    0xF003330B,  # adrp x11, #0x7e38000
    0xB948B96C,  # ldr  w12, [x11, #0x8b8]        ; display mode == 3 (Movie LV)
    0x71000D9F,  # cmp  w12, #3
    0x54000581,  # b.ne #0x17d50d4
    0xB949096C,  # ldr  w12, [x11, #0x908]        ; menu closed
    0x3500054C,  # cbnz w12, #0x17d50d4
    0xB949E16C,  # ldr  w12, [x11, #0x9e0]        ; playback closed
    0x3500050C,  # cbnz w12, #0x17d50d4
    0xB94A016C,  # ldr  w12, [x11, #0xa00]        ; dialog closed
    0x350004CC,  # cbnz w12, #0x17d50d4
    0xB003342B,  # adrp x11, #0x7e5a000
    0xB948916C,  # ldr  w12, [x11, #0x890]        ; active flag == 1
    0x7100059F,  # cmp  w12, #1
    0x54000441,  # b.ne #0x17d50d4
    0x900333AB,  # adrp x11, #0x7e49000
    0xB946E16D,  # ldr  w13, [x11, #0x6e0]        ; Log Shooting mode (2=Cine EI, 3=Cine EI Quick)
    0x510009AB,  # sub  w11, w13, #2
    0x7100057F,  # cmp  w11, #1
    0x540003A8,  # b.hi #0x17d50d4
    0xB940080C,  # ldr  w12, [x0, #8]             ; presenter id
    0x7100099F,  # cmp  w12, #2
    0x54000149,  # b.ls #0x17d5094
    0x51001D8B,  # sub  w11, w12, #7
    0x7100057F,  # cmp  w11, #1
    0x540000E9,  # b.ls #0x17d5094
    0x51003D8B,  # sub  w11, w12, #0xf
    0x7100157F,  # cmp  w11, #5
    0x54000089,  # b.ls #0x17d5094
    0x51033D8B,  # sub  w11, w12, #0xcf
    0x7100057F,  # cmp  w11, #1
    0x54000228,  # b.hi #0x17d50d4
    0x7100095F,  # cmp  w10, #2                    ; release?
    0x54000160,  # b.eq #0x17d50c4
    0x710009BF,  # cmp  w13, #2                    ; Cine EI (2) vs Cine EI Quick (3)
    0x54000080,  # b.eq #0x17d50b0
    0x52800B0B,  # mov  w11, #0x58
    0x72A0434B,  # movk w11, #0x21a, lsl #16      ; 0x021a0058 (Exposure Index)
    0x14000003,  # b    #0x17d50b8
    0x528014AB,  # mov  w11, #0xa5
    0x72A042CB,  # movk w11, #0x216, lsl #16      ; 0x021600a5 (Switch Base ISO)
    0x0B0A016B,  # add  w11, w11, w10
    0xB900002B,  # str  w11, [x1]
    0xD65F03C0,  # ret
    0x5280002B,  # mov  w11, #1
    0x72A4000B,  # movk w11, #0x2000, lsl #16     ; 0x20000001 (swallow release)
    0xB900002B,  # str  w11, [x1]
    0xD65F03C0,  # ret
    0x1404EF01,  # b    #0x1910cd8                ; tail-branch to stock handler
]


def fo(va):
    return va - 0x10000 if va >= 0x4B0A8F8 else va


def hx(b):
    return ", ".join("0x%02x" % x for x in b)


def enc_bl(src, dst):
    d = dst - src
    assert d % 4 == 0 and -(1 << 27) <= d < (1 << 27)
    return 0x94000000 | ((d // 4) & 0x3FFFFFF)


def enc_b(src, dst):
    d = dst - src
    assert d % 4 == 0 and -(1 << 27) <= d < (1 << 27)
    return 0x14000000 | ((d // 4) & 0x3FFFFFF)


def main(appfw_path, out_dir):
    z = Path(appfw_path).read_bytes()
    assert hashlib.sha256(z).hexdigest() == ZV_SHA, "not ZV-E1 2.02 appFw.so"
    assert len(CAVE_WORDS) * 4 == CAVE_SIZE
    assert CAVE_WORDS[-1] == enc_b(CAVE_VA + CAVE_SIZE - 4, HOOK_ORIG_TARGET)
    assert (CAVE_VA - 0xF3E0) % 24 == 0 and CAVE_SIZE % 24 == 0
    for tn, (tl, th) in TAKEN.items():
        assert not (CAVE_VA < th and tl < CAVE_VA + CAVE_SIZE), f"overlaps {tn}"
    for off in range(CAVE_VA, CAVE_VA + CAVE_SIZE, 24):
        w = struct.unpack_from("<6I", z, off)
        assert w[2] == 0x101 and w[4] == 0 and w[5] == 0, f"non-ABS64 at {off:#x}"

    # Verify cave disassembly invariants
    cave_new = b"".join(struct.pack("<I", w) for w in CAVE_WORDS)
    md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
    dis = list(md.disasm(cave_new, CAVE_VA))
    assert len(dis) == len(CAVE_WORDS)
    for d in dis:
        assert d.mnemonic not in ("bl", "blr", "br", "svc", "stp", "ldp"), f"unexpected {d.mnemonic}"

    # Verify stock bytes in appFw.so
    hook_old = struct.unpack_from("<I", z, fo(HOOK_VA))[0]
    assert hook_old == HOOK_OLD_WORD == enc_bl(HOOK_VA, HOOK_ORIG_TARGET)
    hook_new = enc_bl(HOOK_VA, CAVE_VA)
    assert struct.unpack_from("<Q", z, fo(PTR1_VA))[0] == PTR1_OLD
    assert struct.unpack_from("<Q", z, fo(PTR2_VA))[0] == PTR2_OLD
    assert struct.unpack_from("<Q", z, fo(SLOT1_VA))[0] == 0
    assert struct.unpack_from("<Q", z, fo(SLOT2_VA))[0] == 0

    def patch_tbl(va, new_x, new_y):
        old = bytearray(z[fo(va):fo(va) + 0x2C])
        assert struct.unpack_from("<IIIIII", old, 0x10) == (0x13D, 0x1BF, 0x48, 0x1E, 0xB1, 0x0200653B)
        assert struct.unpack_from("<I", old, 0x28)[0] == 0x02066025
        new = bytearray(old)
        struct.pack_into("<III", new, 0x10, new_x, new_y, 0xA8)
        struct.pack_into("<I", new, 0x28, 0x02066026)
        return bytes(old), bytes(new)

    tbl1_old, tbl1_new = patch_tbl(TBL1_VA, 0x108, 0x1BF)
    tbl2_old, tbl2_new = patch_tbl(TBL2_VA, 0x12F, 0x253)
    cave_old = z[CAVE_VA:CAVE_VA + CAVE_SIZE]
    slot1_old, slot1_new = struct.pack("<Q", 0), struct.pack("<Q", SLOT1_NEW)
    slot2_old, slot2_new = struct.pack("<Q", 0), struct.pack("<Q", SLOT2_NEW)

    guards = [
        ("hook_pre", HOOK_VA - 16, z[fo(HOOK_VA) - 16:fo(HOOK_VA)]),
        ("hook_post", HOOK_VA + 4, z[fo(HOOK_VA) + 4:fo(HOOK_VA) + 20]),
        ("ptr1_pre", PTR1_VA - 16, z[fo(PTR1_VA) - 16:fo(PTR1_VA)]),
        ("ptr1_post", PTR1_VA + 8, z[fo(PTR1_VA) + 8:fo(PTR1_VA) + 24]),
        ("ptr2_pre", PTR2_VA - 16, z[fo(PTR2_VA) - 16:fo(PTR2_VA)]),
        ("ptr2_post", PTR2_VA + 8, z[fo(PTR2_VA) + 8:fo(PTR2_VA) + 24]),
        ("tbl1_pre", TBL1_VA - 16, z[fo(TBL1_VA) - 16:fo(TBL1_VA)]),
        ("tbl1_post", TBL1_VA + 0x2C, z[fo(TBL1_VA) + 0x2C:fo(TBL1_VA) + 0x3C]),
        ("tbl2_pre", TBL2_VA - 16, z[fo(TBL2_VA) - 16:fo(TBL2_VA)]),
        ("tbl2_post", TBL2_VA + 0x2C, z[fo(TBL2_VA) + 0x2C:fo(TBL2_VA) + 0x3C]),
        ("slot1_pre", SLOT1_VA - 16, z[fo(SLOT1_VA) - 16:fo(SLOT1_VA)]),
        ("slot1_post", SLOT1_VA + 8, z[fo(SLOT1_VA) + 8:fo(SLOT1_VA) + 24]),
        ("slot2_pre", SLOT2_VA - 16, z[fo(SLOT2_VA) - 16:fo(SLOT2_VA)]),
        ("slot2_post", SLOT2_VA + 8, z[fo(SLOT2_VA) + 8:fo(SLOT2_VA) + 24]),
    ]

    h = [
        f"/* Generated by gen_ceiui_zv.py for {DESIGN} (appFw.so sha256 {ZV_SHA[:16]}...). Do not edit. */",
        f'#define CU_DESIGN "{DESIGN}"',
        f"#define CU_CAVE_VA 0x{CAVE_VA:x}u",
        f"#define CU_CAVE_SIZE {CAVE_SIZE}u",
        f"#define CU_HOOK_VA 0x{HOOK_VA:x}u",
        f"#define CU_HOOK_OLD 0x{hook_old:08x}u",
        f"#define CU_HOOK_NEW 0x{hook_new:08x}u",
        f"#define CU_PTR1_VA 0x{PTR1_VA:x}u",
        f"#define CU_PTR1_OLD 0x{PTR1_OLD:x}ULL",
        f"#define CU_PTR1_NEW 0x{PTR1_NEW:x}ULL",
        f"#define CU_PTR2_VA 0x{PTR2_VA:x}u",
        f"#define CU_PTR2_OLD 0x{PTR2_OLD:x}ULL",
        f"#define CU_PTR2_NEW 0x{PTR2_NEW:x}ULL",
        f"#define CU_TBL1_VA 0x{TBL1_VA:x}u",
        f"#define CU_TBL2_VA 0x{TBL2_VA:x}u",
        "#define CU_TBL_SIZE 44u",
        f"#define CU_SLOT1_VA 0x{SLOT1_VA:x}u",
        f"#define CU_SLOT1_NEW 0x{SLOT1_NEW:016x}ULL",
        f"#define CU_SLOT2_VA 0x{SLOT2_VA:x}u",
        f"#define CU_SLOT2_NEW 0x{SLOT2_NEW:016x}ULL",
        f"#define CU_EI_LOW_VA 0x{EI_IDX_LOW_VA:x}u",
        f"#define CU_EI_HIGH_VA 0x{EI_IDX_HIGH_VA:x}u",
        "struct cu_guard { u32 va; u32 len; u8 bytes[16]; };",
        f"static const struct cu_guard cu_guards[{len(guards)}] = {{",
    ]
    for nm, va, bs in guards:
        assert len(bs) == 16
        h.append(f"    {{ 0x{va:x}u, 16u, {{ {hx(bs)} }} }}, /* {nm} */")
    h += [
        "};",
        f"static const u8 cu_cave_old[{CAVE_SIZE}] = {{ {hx(cave_old)} }};",
        f"static const u8 cu_cave_new[{CAVE_SIZE}] = {{ {hx(cave_new)} }};",
        f"static const u8 cu_tbl1_old[44] = {{ {hx(tbl1_old)} }};",
        f"static const u8 cu_tbl1_new[44] = {{ {hx(tbl1_new)} }};",
        f"static const u8 cu_tbl2_old[44] = {{ {hx(tbl2_old)} }};",
        f"static const u8 cu_tbl2_new[44] = {{ {hx(tbl2_new)} }};",
    ]

    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / f"expected_cu_{DESIGN}.h").write_bytes(("\n".join(h) + "\n").encode("ascii"))

    des = {
        "design": DESIGN,
        "build": "zve1_202",
        "camera": "ZV-E1, firmware 2.02",
        "title": "Optional Cine EI UI enhancements (OFFLINE-EMULATED ONLY): Main 1 Base ISO/EI dashboard tiles + Control Wheel Right shortcut (Base ISO / Exposure Index) + initial EI index normalization",
        "artifact_sha256": {"appFw.so": ZV_SHA},
        "window": [hex(CAVE_VA), hex(CAVE_VA + CAVE_SIZE)],
        "hooks": [hex(HOOK_VA)],
        "exclusive_with": ["shutterangle3 (hook 0x1f7c718)"],
        "patches": [
            {"binary": "appFw.so", "kind": "cave", "va": hex(CAVE_VA), "old": cave_old.hex(), "new": cave_new.hex()},
            {"binary": "appFw.so", "kind": "tbl1", "va": hex(TBL1_VA), "old": tbl1_old.hex(), "new": tbl1_new.hex()},
            {"binary": "appFw.so", "kind": "tbl2", "va": hex(TBL2_VA), "old": tbl2_old.hex(), "new": tbl2_new.hex()},
            {"binary": "appFw.so", "kind": "slot1", "va": hex(SLOT1_VA), "old": slot1_old.hex(), "new": slot1_new.hex()},
            {"binary": "appFw.so", "kind": "slot2", "va": hex(SLOT2_VA), "old": slot2_old.hex(), "new": slot2_new.hex()},
            {"binary": "appFw.so", "kind": "ptr1", "va": hex(PTR1_VA), "old_rel": hex(PTR1_OLD), "new_rel": hex(PTR1_NEW)},
            {"binary": "appFw.so", "kind": "ptr2", "va": hex(PTR2_VA), "old_rel": hex(PTR2_OLD), "new_rel": hex(PTR2_NEW)},
            {"binary": "appFw.so", "kind": "hook", "va": hex(HOOK_VA), "old": struct.pack("<I", hook_old).hex(), "new": struct.pack("<I", hook_new).hex()},
        ],
        "runtime_normalize": [
            {"va": hex(EI_IDX_LOW_VA), "if_eq": 0xD, "set": 7},
            {"va": hex(EI_IDX_HIGH_VA), "if_eq": 0x19, "set": 0x13},
        ],
        "not_checked": ["on a camera (OFFLINE-EMULATED ONLY)"],
    }
    (out / f"{DESIGN}.json").write_bytes((json.dumps(des, indent=1) + "\n").encode("utf8"))
    print(f"{DESIGN}: {len(guards)} guards, 8 static/reloc sites (cave {CAVE_SIZE} B at {CAVE_VA:#x}, hook {HOOK_VA:#x}: {hook_old:#x} -> {hook_new:#x})")


if __name__ == "__main__":
    main(*sys.argv[1:3])
