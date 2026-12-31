# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Arcane Lantern <https://github.com/ArcaneLantern>
# Copyright (C) 2026 Maximapple (contributor; see NOTICE)
"""Unicorn ARM64 emulation of ceiui_zv_v1:
  1. Control Wheel Right cave (appFw+0x17d5000, 54 insns) across 14 behavioral cases
  2. All three freestanding helper libraries (libJit_zv_c49.so, c50, c51):
     check(stock=READY) -> apply(DONE + EI normalize) -> check(APPLIED) -> idempotent apply(NOTHING TO DO)
     -> guard mismatch refusal -> putback(DONE) -> check(READY) -> idempotent putback(NOTHING TO DO)

Usage:
  python emu_ceiui.py /path/to/appFw.so contrib/zv-e1/cineei/ceiui/ceiui_zv_v1.json HELPER_ZV_DIR
"""
import json
import struct
import sys
from pathlib import Path
from elftools.elf.elffile import ELFFile
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_INTR
from unicorn import arm64_const as A

APPFW = Path(sys.argv[1])
DES = json.loads(Path(sys.argv[2]).read_text())
HZ = Path(sys.argv[3])

BASE = 0x7F60000000
CAVE_VA = 0x17D5000
HOOK_VA = 0x1F7C718
ORIG_TARGET = 0x1910CD8
STOP = 0x7FF0000000
STACK = 0x7F00000000
EVT_PTR = 0x7F01000000
OBJ_PTR = 0x7F01001000
SO_BASE = 0x7F50000000
LIB_SIZE = 0x5F40000  # covers .text, .data.rel.ro, .data
BSS_END = 0x7E60000

app = APPFW.read_bytes()
def fo(va): return va - 0x10000 if va >= 0x4B0A8F8 else va

passed = 0
def chk(cond, msg):
    global passed
    if not cond:
        print("FAIL:", msg)
        sys.exit(1)
    passed += 1
    print("PASS:", msg)


def emu_cave_case(name, evt_in, lv=3, menu=0, pb=0, dlg=0, active=1, log_mode=2, pres=0):
    mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    mu.mem_map(BASE + 0x17D5000, 0x1000)
    mu.mem_map(BASE + 0x7E38000, 0x1000)
    mu.mem_map(BASE + 0x7E49000, 0x1000)
    mu.mem_map(BASE + 0x7E5A000, 0x1000)
    mu.mem_map(BASE + ORIG_TARGET - 0xCD8, 0x1000)
    mu.mem_map(EVT_PTR, 0x1000)
    mu.mem_map(OBJ_PTR, 0x1000)
    mu.mem_map(STOP, 0x1000)
    cave_bytes = bytes.fromhex(DES["patches"][0]["new"])
    mu.mem_write(BASE + CAVE_VA, cave_bytes)
    mu.mem_write(BASE + 0x7E388B8, struct.pack("<I", lv))
    mu.mem_write(BASE + 0x7E38908, struct.pack("<I", menu))
    mu.mem_write(BASE + 0x7E389E0, struct.pack("<I", pb))
    mu.mem_write(BASE + 0x7E38A00, struct.pack("<I", dlg))
    mu.mem_write(BASE + 0x7E5A890, struct.pack("<I", active))
    mu.mem_write(BASE + 0x7E496E0, struct.pack("<I", log_mode))
    mu.mem_write(OBJ_PTR + 8, struct.pack("<I", pres))
    mu.mem_write(EVT_PTR, struct.pack("<I", evt_in))
    mu.mem_write(BASE + ORIG_TARGET, struct.pack("<I", 0xD65F03C0))  # ret marker at stock handler
    mu.reg_write(A.UC_ARM64_REG_X0, OBJ_PTR)
    mu.reg_write(A.UC_ARM64_REG_X1, EVT_PTR)
    mu.reg_write(A.UC_ARM64_REG_LR, STOP)
    mu.emu_start(BASE + CAVE_VA, STOP, count=200)
    evt_out = struct.unpack("<I", mu.mem_read(EVT_PTR, 4))[0]
    pc = mu.reg_read(A.UC_ARM64_REG_PC)
    return evt_out, pc == STOP


# 1. Cave tests (14 cases)
for nm, kw, want in [
    ("Cine EI press -> Base ISO", dict(evt_in=0x02010009, log_mode=2, pres=0), 0x021600A5),
    ("Cine EI repeat -> Base ISO+1", dict(evt_in=0x0201000A, log_mode=2, pres=1), 0x021600A6),
    ("Cine EI release -> swallowed", dict(evt_in=0x0201000B, log_mode=2, pres=2), 0x20000001),
    ("Cine EI Quick press -> EI", dict(evt_in=0x02010009, log_mode=3, pres=7), 0x021A0058),
    ("Cine EI Quick repeat -> EI+1", dict(evt_in=0x0201000A, log_mode=3, pres=8), 0x021A0059),
    ("Cine EI Quick release -> swallowed", dict(evt_in=0x0201000B, log_mode=3, pres=15), 0x20000001),
    ("pres 20 (allowed)", dict(evt_in=0x02010009, log_mode=2, pres=20), 0x021600A5),
    ("pres 207 (allowed)", dict(evt_in=0x02010009, log_mode=2, pres=207), 0x021600A5),
    ("other button untouched", dict(evt_in=0x02010008, log_mode=2, pres=0), 0x02010008),
    ("stills mode untouched", dict(evt_in=0x02010009, lv=1, log_mode=2, pres=0), 0x02010009),
    ("menu open untouched", dict(evt_in=0x02010009, menu=1, log_mode=2, pres=0), 0x02010009),
    ("playback open untouched", dict(evt_in=0x02010009, pb=1, log_mode=2, pres=0), 0x02010009),
    ("Log Flexible ISO untouched", dict(evt_in=0x02010009, log_mode=1, pres=0), 0x02010009),
    ("other presenter untouched", dict(evt_in=0x02010009, log_mode=2, pres=50), 0x02010009),
]:
    got, ok = emu_cave_case(nm, **kw)
    chk(ok and got == want, f"cave: {nm} (got {got:#x}, want {want:#x})")


# 2. Helper .so emulation (c49, c50, c51)
def make_mem():
    mem = bytearray(LIB_SIZE)
    mem[:0x4B0A8F8] = app[:0x4B0A8F8]
    # Map .data.rel.ro and .data segments shifted by -0x10000
    tail = len(app) - 0x4AFA8F8
    mem[0x4B0A8F8:0x4B0A8F8 + tail] = app[0x4AFA8F8:0x4AFA8F8 + tail]
    # Relocate the two dashboard pointers to runtime BASE + rel
    for p in DES["patches"]:
        if p["kind"] in ("ptr1", "ptr2"):
            va = int(p["va"], 16)
            struct.pack_into("<Q", mem, va, BASE + int(p["old_rel"], 16))
    bss = bytearray(0x2000)
    struct.pack_into("<I", bss, 0x1A0, 0xD)   # 0x7e4b1a0
    struct.pack_into("<I", bss, 0x1D8, 0x19)  # 0x7e4b1d8
    return mem, bss


def run_so(so_path, mem, bss):
    with open(so_path, "rb") as f:
        ef = ELFFile(f)
        dt_needed = []
        dyn = ef.get_section_by_name(".dynamic")
        if dyn:
            for t in dyn.iter_tags():
                if t.entry.d_tag == "DT_NEEDED":
                    dt_needed.append(t.needed)
        assert dt_needed == [], f"{so_path.name} DT_NEEDED={dt_needed}"
        raw_so = so_path.read_bytes()
        mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
        mu.mem_map(SO_BASE, 0x40000)
        for seg in ef.iter_segments():
            if seg["p_type"] == "PT_LOAD":
                off, va, fsz = seg["p_offset"], seg["p_vaddr"], seg["p_filesz"]
                mu.mem_write(SO_BASE + va, raw_so[off:off + fsz])
        # Apply R_AARCH64_RELATIVE before reading .init_array
        rd = ef.get_section_by_name(".rela.dyn")
        if rd:
            for r in rd.iter_relocations():
                if r["r_info_type"] == 1027:
                    mu.mem_write(SO_BASE + r["r_offset"], struct.pack("<Q", SO_BASE + r["r_addend"]))
        init_va = None
        for t in dyn.iter_tags():
            if t.entry.d_tag == "DT_INIT":
                init_va = SO_BASE + t.entry.d_val
        if init_va is None:
            ia = ef.get_section_by_name(".init_array")
            init_va = struct.unpack("<Q", mu.mem_read(SO_BASE + ia["sh_addr"], 8))[0]
        assert init_va > SO_BASE, f"bad init_va={init_va:#x}"
    mu.mem_map(STACK, 0x20000)
    mu.mem_map(STOP, 0x1000)
    mu.reg_write(A.UC_ARM64_REG_SP, STACK + 0x1F000)
    mu.reg_write(A.UC_ARM64_REG_LR, STOP)

    maps_bytes = f"{BASE:x}-{BASE+0x4b0b000:x} r-xp 00000000 00:01 1 /usr/lib/appFw.so\n".encode()
    res_buf = bytearray()
    fds = {}
    writes_done = []

    def mem_read(at, n):
        if BASE <= at < BASE + len(mem) and at + n <= BASE + len(mem):
            return bytes(mem[at - BASE:at - BASE + n])
        if BASE + 0x7E4B000 <= at < BASE + 0x7E4D000 and at + n <= BASE + 0x7E4D000:
            o = at - (BASE + 0x7E4B000)
            return bytes(bss[o:o + n])
        return None

    def mem_write(at, bs):
        writes_done.append((at - BASE, len(bs)))
        if BASE <= at < BASE + len(mem) and at + len(bs) <= BASE + len(mem):
            mem[at - BASE:at - BASE + len(bs)] = bs
            return True
        if BASE + 0x7E4B000 <= at < BASE + 0x7E4D000 and at + len(bs) <= BASE + 0x7E4D000:
            o = at - (BASE + 0x7E4B000)
            bss[o:o + len(bs)] = bs
            return True
        return False

    def read_cstr(addr):
        out = bytearray()
        for k in range(256):
            b = mu.mem_read(addr + k, 1)[0]
            if b == 0: break
            out.append(b)
        return out.decode("ascii", "replace")

    def hook_intr(uc, intno, _):
        nr = uc.reg_read(A.UC_ARM64_REG_X8)
        a0 = uc.reg_read(A.UC_ARM64_REG_X0)
        a1 = uc.reg_read(A.UC_ARM64_REG_X1)
        a2 = uc.reg_read(A.UC_ARM64_REG_X2)
        a3 = uc.reg_read(A.UC_ARM64_REG_X3)
        if nr == 175:  # geteuid
            uc.reg_write(A.UC_ARM64_REG_X0, 0)
        elif nr == 56:  # openat
            path = read_cstr(a1)
            if path.endswith("readcheck_result.txt"):
                fds[3] = ("res", 0); uc.reg_write(A.UC_ARM64_REG_X0, 3)
            elif path.endswith("/maps"):
                fds[4] = ("maps", 0); uc.reg_write(A.UC_ARM64_REG_X0, 4)
            elif path.endswith("/mem"):
                fds[5] = ("mem", 0); uc.reg_write(A.UC_ARM64_REG_X0, 5)
            else:
                uc.reg_write(A.UC_ARM64_REG_X0, (-2) & ((1 << 64) - 1))
        elif nr == 57:  # close
            fds.pop(a0, None); uc.reg_write(A.UC_ARM64_REG_X0, 0)
        elif nr == 63:  # read
            kind, pos = fds[a0]
            assert kind == "maps"
            chunk = maps_bytes[pos:pos + a2]
            if chunk: uc.mem_write(a1, chunk)
            fds[a0] = (kind, pos + len(chunk))
            uc.reg_write(A.UC_ARM64_REG_X0, len(chunk))
        elif nr == 64:  # write
            kind, _ = fds[a0]
            assert kind == "res"
            res_buf.extend(uc.mem_read(a1, a2))
            uc.reg_write(A.UC_ARM64_REG_X0, a2)
        elif nr == 67:  # pread64
            bs = mem_read(a3, a2)
            if bs is None:
                uc.reg_write(A.UC_ARM64_REG_X0, (-5) & ((1 << 64) - 1))
            else:
                uc.mem_write(a1, bs)
                uc.reg_write(A.UC_ARM64_REG_X0, len(bs))
        elif nr == 68:  # pwrite64
            bs = bytes(uc.mem_read(a1, a2))
            if not mem_write(a3, bs):
                uc.reg_write(A.UC_ARM64_REG_X0, (-5) & ((1 << 64) - 1))
            else:
                uc.reg_write(A.UC_ARM64_REG_X0, len(bs))
        else:
            raise AssertionError(f"unexpected syscall {nr}")

    mu.hook_add(UC_HOOK_INTR, hook_intr)
    mu.emu_start(init_va, STOP, count=200000)
    return res_buf.decode("ascii", "replace"), writes_done


c49, c50, c51 = HZ / "libJit_zv_c49.so", HZ / "libJit_zv_c50.so", HZ / "libJit_zv_c51.so"
mem, bss = make_mem()

t, w = run_so(c49, mem, bss)
chk("verdict: READY" in t and not w, "c49 check on stock -> READY, 0 writes")

t, w = run_so(c50, mem, bss)
chk("DONE: every site holds the target bytes (apply)" in t and len(w) == 10, f"c50 apply -> DONE, 10 writes (8 sites + 2 EI norm)")
chk(struct.unpack_from("<I", bss, 0x1A0)[0] == 7 and struct.unpack_from("<I", bss, 0x1D8)[0] == 0x13, "c50 normalized EI indices 0xd->7 and 0x19->0x13")

t, w = run_so(c49, mem, bss)
chk("verdict: APPLIED" in t and not w, "c49 check on applied -> APPLIED, 0 writes")

t, w = run_so(c50, mem, bss)
chk("NOTHING TO DO" in t and not w, "c50 re-apply -> NOTHING TO DO, 0 writes")

t, w = run_so(c51, mem, bss)
chk("DONE: every site holds the stock bytes (put back)" in t and len(w) == 8, "c51 put back -> DONE, 8 writes")

t, w = run_so(c49, mem, bss)
chk("verdict: READY" in t and not w, "c49 check after put back -> READY, 0 writes")

t, w = run_so(c51, mem, bss)
chk("NOTHING TO DO" in t and not w, "c51 re-putback -> NOTHING TO DO, 0 writes")

# Guard mismatch refusal
mem[HOOK_VA - 4] ^= 0xFF
t, w = run_so(c50, mem, bss)
chk("refused:" in t and not w, "c50 guard mismatch -> refused, 0 writes")

print(f"{passed} passed, 0 failed")
