/*
 * SPDX-License-Identifier: GPL-3.0-only
 * Copyright (C) 2026 Arcane Lantern <https://github.com/ArcaneLantern>
 * Copyright (C) 2026 Maximapple (contributor; see NOTICE)
 *
 * ZV-E1 2.02 Cine EI UI Enhancements (Main 1 Base ISO/EI tiles + Wheel Right shortcut + EI index normalization).
 * Volatile RAM only, freestanding aarch64, zero DT_NEEDED, full guards + rollback.
 *
 *   LEVEL 49: check.    Read-only verification of all 14 guards and 8 sites. Zero writes.
 *   LEVEL 50: apply.    Cave -> tbl1/tbl2 -> slot1/slot2 -> ptr1/ptr2 -> hook LAST, then EI index normalize.
 *   LEVEL 51: put back. Hook FIRST -> ptr1/ptr2 -> slot1/slot2 -> tbl1/tbl2 -> cave.
 *
 * OFFLINE-EMULATED ONLY — not yet tested on physical hardware.
 */
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned int u32;
typedef unsigned long long u64;
typedef long long i64;

#include "expected_cu_ceiui_zv_v1.h"

#ifndef LEVEL
#define LEVEL 49
#endif
#ifndef TEST_ROOT
#define TEST_ROOT ""
#endif
#define RESULT_PATH TEST_ROOT "/tmp_wbshd/readcheck_result.txt"
#define MAPS_PATH TEST_ROOT "/proc/self/maps"
#define MEM_PATH TEST_ROOT "/proc/self/mem"

#define NR_openat 56
#define NR_close 57
#define NR_read 63
#define NR_write 64
#define NR_pread64 67
#define NR_pwrite64 68
#define NR_geteuid 175
#define AT_FDCWD (-100)
#define O_RDONLY_ 0
#define O_RDWR_ 2
#define O_NEW_ (1 | 0x40 | 0x80)

__attribute__((noinline)) static i64 sc(i64 nr, i64 a0, i64 a1, i64 a2, i64 a3, i64 a4, i64 a5)
{
    register i64 x8 __asm__("x8") = nr;
    register i64 x0 __asm__("x0") = a0;
    register i64 x1 __asm__("x1") = a1;
    register i64 x2 __asm__("x2") = a2;
    register i64 x3 __asm__("x3") = a3;
    register i64 x4 __asm__("x4") = a4;
    register i64 x5 __asm__("x5") = a5;
    __asm__ volatile("svc #0" : "+r"(x0) : "r"(x8), "r"(x1), "r"(x2), "r"(x3), "r"(x4), "r"(x5) : "memory", "cc");
    return x0;
}

static char ob[1024];
static u32 on;
static i64 ofd = -1;
static u64 out_total;

static void ofl(void)
{
    u32 d = 0;
    while (ofd >= 0 && d < on) {
        i64 w = sc(NR_write, ofd, (i64)(ob + d), (i64)(on - d), 0, 0, 0);
        if (w == -4) continue;
        if (w <= 0) break;
        d += (u32)w;
    }
    out_total += d;
    on = 0;
}
static void pc(char c) { if (on >= sizeof ob) ofl(); ob[on++] = c; }
static void ps(const char *s) { while (*s) pc(*s++); }
static void pd(u64 v)
{
    char t[24];
    int n = 0;
    if (!v) { pc('0'); return; }
    while (v && n < 24) { t[n++] = (char)('0' + v % 10u); v /= 10u; }
    while (n) pc(t[--n]);
}
static void px(u64 v)
{
    static const char h[] = "0123456789abcdef";
    int s = 60, st = 0;
    ps("0x");
    for (; s >= 0; s -= 4) {
        u32 nib = (u32)((v >> s) & 15u);
        if (nib || st || s == 0) { pc(h[nib]); st = 1; }
    }
}

static i64 memfd = -1;
static u64 lo;

static int rd(u64 at, void *dst, u32 n)
{
    u8 *p = (u8 *)dst;
    u32 d = 0;
    while (d < n) {
        i64 r = sc(NR_pread64, memfd, (i64)(p + d), (i64)(n - d), (i64)(at + d), 0, 0);
        if (r == -4) continue;
        if (r <= 0) return 0;
        d += (u32)r;
    }
    return 1;
}
#if LEVEL != 49
static int wr(u64 at, const void *src, u32 n)
{
    const u8 *p = (const u8 *)src;
    u32 d = 0;
    while (d < n) {
        i64 w = sc(NR_pwrite64, memfd, (i64)(p + d), (i64)(n - d), (i64)(at + d), 0, 0);
        if (w == -4) continue;
        if (w <= 0) return 0;
        d += (u32)w;
    }
    return 1;
}
#endif

static int eq_bytes(const u8 *a, const u8 *b, u32 n)
{
    for (u32 i = 0; i < n; i++)
        if (a[i] != b[i]) return 0;
    return 1;
}

static void check_maps_line(char *line, u32 ll, u32 *found)
{
    while (ll > 0 && line[ll - 1] == '\r') ll--;
    line[ll] = 0;
    if (ll > 9 && line[ll - 9] == '/' && line[ll - 8] == 'a' && line[ll - 7] == 'p' && line[ll - 6] == 'p' &&
        line[ll - 5] == 'F' && line[ll - 4] == 'w' && line[ll - 3] == '.' && line[ll - 2] == 's' && line[ll - 1] == 'o') {
        u32 p = 0, sd = 0;
        u64 start = 0;
        int ok = 1;
        while (p < ll && line[p] != '-') {
            char h = line[p];
            u32 v = (h >= '0' && h <= '9') ? (u32)(h - '0') : (h >= 'a' && h <= 'f') ? (u32)(h - 'a' + 10) : 99u;
            if (v == 99u) { ok = 0; break; }
            start = (start << 4) | v;
            sd++; p++;
        }
        if (sd == 0 || p >= ll || line[p] != '-') ok = 0;
        while (ok && p < ll && line[p] != ' ') p++;
        if (ok && p + 6 < ll && line[p] == ' ' && line[p + 1] == 'r' && line[p + 2] == '-' && line[p + 3] == 'x' && line[p + 4] == 'p' && line[p + 5] == ' ') {
            u64 off = 0;
            u32 q = p + 6, od = 0;
            while (q < ll && line[q] != ' ') {
                char h = line[q];
                u32 v = (h >= '0' && h <= '9') ? (u32)(h - '0') : (h >= 'a' && h <= 'f') ? (u32)(h - 'a' + 10) : 99u;
                if (v == 99u) { od = 0; break; }
                off = (off << 4) | v;
                od++; q++;
            }
            if (od > 0 && q < ll && line[q] == ' ' && off == 0) { lo = start; (*found)++; }
        }
    }
}

static int find_base(void)
{
    i64 fd = sc(NR_openat, AT_FDCWD, (i64)MAPS_PATH, O_RDONLY_, 0, 0, 0);
    char chunk[1024], line[320];
    u32 ll = 0, found = 0;
    int over = 0;
    if (fd < 0) return 0;
    for (;;) {
        i64 got = sc(NR_read, fd, (i64)chunk, sizeof chunk, 0, 0, 0);
        if (got == -4) continue;
        if (got <= 0) break;
        for (i64 k = 0; k < got; k++) {
            char c = chunk[k];
            if (c != '\n') {
                if (ll < sizeof line - 1) line[ll++] = c;
                else over = 1;
                continue;
            }
            if (!over) check_maps_line(line, ll, &found);
            ll = 0; over = 0;
        }
    }
    if (!over && ll > 0) check_maps_line(line, ll, &found);
    sc(NR_close, fd, 0, 0, 0, 0, 0);
    return found == 1;
}

enum { S_STOCK = 0, S_TARGET = 1, S_OTHER = 2, S_UNREAD = 3 };
static u32 guards_bad, n_stock, n_target, n_other, n_unread;

static int state_buf(u32 va, const u8 *old_b, const u8 *new_b, u32 n)
{
    u8 got[CU_CAVE_SIZE];
    if (!rd(lo + va, got, n)) { n_unread++; return S_UNREAD; }
    if (eq_bytes(got, old_b, n)) { n_stock++; return S_STOCK; }
    if (eq_bytes(got, new_b, n)) { n_target++; return S_TARGET; }
    n_other++;
    return S_OTHER;
}

static int state_u64(u32 va, u64 old_v, u64 new_v)
{
    u64 got = 0;
    if (!rd(lo + va, &got, 8)) { n_unread++; return S_UNREAD; }
    if (got == old_v) { n_stock++; return S_STOCK; }
    if (got == new_v) { n_target++; return S_TARGET; }
    n_other++;
    return S_OTHER;
}

static void survey(void)
{
    u8 got[16];
    u32 h_old = CU_HOOK_OLD, h_new = CU_HOOK_NEW;
    guards_bad = n_stock = n_target = n_other = n_unread = 0;
    for (u32 i = 0; i < sizeof(cu_guards) / sizeof(cu_guards[0]); i++) {
        if (!rd(lo + cu_guards[i].va, got, cu_guards[i].len) || !eq_bytes(got, cu_guards[i].bytes, cu_guards[i].len)) {
            ps("  guard "); px(cu_guards[i].va); ps(" !! not as designed\n");
            guards_bad++;
        }
    }
    if (state_buf(CU_CAVE_VA, cu_cave_old, cu_cave_new, CU_CAVE_SIZE) == S_OTHER) ps("  cave  !! other\n");
    if (state_buf(CU_TBL1_VA, cu_tbl1_old, cu_tbl1_new, CU_TBL_SIZE) == S_OTHER) ps("  tbl1  !! other\n");
    if (state_buf(CU_TBL2_VA, cu_tbl2_old, cu_tbl2_new, CU_TBL_SIZE) == S_OTHER) ps("  tbl2  !! other\n");
    if (state_u64(CU_SLOT1_VA, 0ULL, CU_SLOT1_NEW) == S_OTHER) ps("  slot1 !! other\n");
    if (state_u64(CU_SLOT2_VA, 0ULL, CU_SLOT2_NEW) == S_OTHER) ps("  slot2 !! other\n");
    if (state_u64(CU_PTR1_VA, lo + CU_PTR1_OLD, lo + CU_PTR1_NEW) == S_OTHER) ps("  ptr1  !! other\n");
    if (state_u64(CU_PTR2_VA, lo + CU_PTR2_OLD, lo + CU_PTR2_NEW) == S_OTHER) ps("  ptr2  !! other\n");
    if (state_buf(CU_HOOK_VA, (const u8 *)&h_old, (const u8 *)&h_new, 4) == S_OTHER) ps("  hook  !! other\n");
    ps("  sites: stock="); pd(n_stock); ps(" target="); pd(n_target); ps(" other="); pd(n_other); ps(" unread="); pd(n_unread); ps(" guards_bad="); pd(guards_bad); pc('\n');
}

#if LEVEL != 49
static int wr_check(u32 va, const u8 *b, u32 n)
{
    u8 back[CU_CAVE_SIZE];
    if (!wr(lo + va, b, n)) return 0;
    if (!rd(lo + va, back, n)) return 0;
    return eq_bytes(back, b, n);
}
static int wr_u64(u32 va, u64 v) { return wr_check(va, (const u8 *)&v, 8); }

static void restore_all(int to_target)
{
    int ok = 1;
    u32 h_old = CU_HOOK_OLD, h_new = CU_HOOK_NEW;
    if (to_target) {
        ok &= wr_check(CU_CAVE_VA, cu_cave_new, CU_CAVE_SIZE);
        ok &= wr_check(CU_TBL1_VA, cu_tbl1_new, CU_TBL_SIZE);
        ok &= wr_check(CU_TBL2_VA, cu_tbl2_new, CU_TBL_SIZE);
        ok &= wr_u64(CU_SLOT1_VA, CU_SLOT1_NEW);
        ok &= wr_u64(CU_SLOT2_VA, CU_SLOT2_NEW);
        ok &= wr_u64(CU_PTR1_VA, lo + CU_PTR1_NEW);
        ok &= wr_u64(CU_PTR2_VA, lo + CU_PTR2_NEW);
        ok &= wr_check(CU_HOOK_VA, (const u8 *)&h_new, 4);
    } else {
        ok &= wr_check(CU_HOOK_VA, (const u8 *)&h_old, 4);
        ok &= wr_u64(CU_PTR2_VA, lo + CU_PTR2_OLD);
        ok &= wr_u64(CU_PTR1_VA, lo + CU_PTR1_OLD);
        ok &= wr_u64(CU_SLOT2_VA, 0ULL);
        ok &= wr_u64(CU_SLOT1_VA, 0ULL);
        ok &= wr_check(CU_TBL2_VA, cu_tbl2_old, CU_TBL_SIZE);
        ok &= wr_check(CU_TBL1_VA, cu_tbl1_old, CU_TBL_SIZE);
        ok &= wr_check(CU_CAVE_VA, cu_cave_old, CU_CAVE_SIZE);
    }
    ps(ok ? "NOT DONE: a step failed; every site this run touched was put back\n"
          : "!! UNDO INCOMPLETE: main-processor memory may be partly changed; cold boot the camera (battery out) before anything else\n");
}
#endif

static void level(void)
{
    survey();
#if LEVEL == 49
    if (guards_bad || n_other || n_unread || (n_stock && n_target))
        ps("== level 49 verdict: NOT READY: see the lines above\n");
    else if (n_stock == 8)
        ps("== level 49 verdict: READY: every guard is as in the file and every site holds the stock bytes\n");
    else
        ps("== level 49 verdict: APPLIED: every site holds the design's bytes\n");
#elif LEVEL == 50
    if (!guards_bad && n_target == 8 && !n_stock && !n_other && !n_unread) {
        ps("NOTHING TO DO: every site already holds the target bytes (apply)\n");
        return;
    }
    if (guards_bad || n_stock != 8 || n_target || n_other || n_unread) {
        ps("refused: a guard or a site is not as designed (see above); nothing is written\n");
        return;
    }
    ofl();
    {
        u32 h_new = CU_HOOK_NEW;
        int ok = 1;
        ok = ok && wr_check(CU_CAVE_VA, cu_cave_new, CU_CAVE_SIZE);
        ok = ok && wr_check(CU_TBL1_VA, cu_tbl1_new, CU_TBL_SIZE);
        ok = ok && wr_check(CU_TBL2_VA, cu_tbl2_new, CU_TBL_SIZE);
        ok = ok && wr_u64(CU_SLOT1_VA, CU_SLOT1_NEW);
        ok = ok && wr_u64(CU_SLOT2_VA, CU_SLOT2_NEW);
        ok = ok && wr_u64(CU_PTR1_VA, lo + CU_PTR1_NEW);
        ok = ok && wr_u64(CU_PTR2_VA, lo + CU_PTR2_NEW);
        ok = ok && wr_check(CU_HOOK_VA, (const u8 *)&h_new, 4);
        if (ok) {
            u32 v = 0;
            if (rd(lo + CU_EI_LOW_VA, &v, 4) && v == 0xdU) { v = 7U; wr_check(CU_EI_LOW_VA, (const u8 *)&v, 4); }
            if (rd(lo + CU_EI_HIGH_VA, &v, 4) && v == 0x19U) { v = 0x13U; wr_check(CU_EI_HIGH_VA, (const u8 *)&v, 4); }
            survey();
            if (!guards_bad && n_target == 8 && !n_stock && !n_other && !n_unread) {
                ps("DONE: every site holds the target bytes (apply)\n");
                return;
            }
            ps("!! the final check failed\n");
        }
        restore_all(0);
    }
#else
    if (!guards_bad && n_stock == 8 && !n_target && !n_other && !n_unread) {
        ps("NOTHING TO DO: every site already holds the stock bytes (put back)\n");
        return;
    }
    if (guards_bad || n_target != 8 || n_stock || n_other || n_unread) {
        ps("refused: the guards and sites are not an applied state (see above); nothing is written\n");
        return;
    }
    ofl();
    {
        u32 h_old = CU_HOOK_OLD;
        int ok = 1;
        ok = ok && wr_check(CU_HOOK_VA, (const u8 *)&h_old, 4);
        ok = ok && wr_u64(CU_PTR2_VA, lo + CU_PTR2_OLD);
        ok = ok && wr_u64(CU_PTR1_VA, lo + CU_PTR1_OLD);
        ok = ok && wr_u64(CU_SLOT2_VA, 0ULL);
        ok = ok && wr_u64(CU_SLOT1_VA, 0ULL);
        ok = ok && wr_check(CU_TBL2_VA, cu_tbl2_old, CU_TBL_SIZE);
        ok = ok && wr_check(CU_TBL1_VA, cu_tbl1_old, CU_TBL_SIZE);
        ok = ok && wr_check(CU_CAVE_VA, cu_cave_old, CU_CAVE_SIZE);
        if (ok) {
            survey();
            if (!guards_bad && n_stock == 8 && !n_target && !n_other && !n_unread) {
                ps("DONE: every site holds the stock bytes (put back)\n");
                return;
            }
            ps("!! the final check failed\n");
        }
        restore_all(1);
    }
#endif
}

static void run(void)
{
    i64 fd = sc(NR_openat, AT_FDCWD, (i64)RESULT_PATH, O_NEW_, 0600, 0, 0);
    if (fd < 0) return;
    ofd = fd;
    ps("readcheck 1 level "); pd(LEVEL);
    ps("\neuid "); pd((u64)sc(NR_geteuid, 0, 0, 0, 0, 0, 0));
    ps("\nceiui "); ps(CU_DESIGN); ps(" for ZV-E1 2.02\n");
    if (!find_base()) {
        ps("!! no single r-xp mapping of appFw.so at file offset 0 in /proc/self/maps; nothing is written\n");
    } else {
        memfd = sc(NR_openat, AT_FDCWD, (i64)MEM_PATH, LEVEL == 49 ? O_RDONLY_ : O_RDWR_, 0, 0, 0);
        if (memfd < 0) ps("!! /proc/self/mem cannot be opened; nothing is written\n");
        else {
            ps("appFw.so base "); px(lo); pc('\n');
            level();
            sc(NR_close, memfd, 0, 0, 0, 0, 0);
        }
    }
    ofl();
    ps("== done, bytes written before this line: "); pd(out_total); ps("\n");
    ofl();
    sc(NR_close, ofd, 0, 0, 0, 0, 0);
    ofd = -1;
}

__attribute__((constructor)) static void zv_ceiui_ctor(void) { run(); }
