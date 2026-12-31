# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Arcane Lantern <https://github.com/ArcaneLantern>
# Copyright (C) 2026 Maximapple (contributor; see NOTICE)
"""Build libJit_zv_c49.so (check), c50 (apply), c51 (put back) for ceiui_zv_v1 (Cine EI UI enhancements).

Usage:
  python build_ceiui.py HEADER_DIR OUTPUT_DIR
"""
import hashlib
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
hdr, out = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
out.mkdir(parents=True, exist_ok=True)
lines = []
for lv in (49, 50, 51):
    so = out / ("libJit_zv_c%d.so" % lv)
    subprocess.run([
        sys.executable, "-m", "ziglang", "cc", "-target", "aarch64-linux-gnu", "-std=gnu11", "-O1",
        "-Wall", "-Wextra", "-Werror", "-fPIC", "-shared", "-nostdlib", "-ffreestanding",
        "-fno-stack-protector", "-fno-builtin", "-fno-asynchronous-unwind-tables",
        "-Wl,-soname,libJit.so", "-Wl,--no-undefined", "-Wl,-z,now", "-g0", "-s",
        "-Wl,-z,max-page-size=4096", "-DLEVEL=%d" % lv, "-I", str(hdr),
        str(HERE / "zv_ceiui.c"), "-o", str(so),
    ], check=True, capture_output=True, text=True)
    sz = so.stat().st_size
    assert sz <= 65520, f"{so.name} too large: {sz}"
    lines.append("%s  %d  %s" % (hashlib.sha256(so.read_bytes()).hexdigest(), sz, so.name))
    print(lines[-1])
(out / "pins_ceiui.txt").write_text("\n".join(lines) + "\n")
