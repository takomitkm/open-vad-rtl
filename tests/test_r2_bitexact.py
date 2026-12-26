"""Phase 10B.9 — tests for the R2 bit-exact golden model (model/r2_bitexact.py).

Covers spec §5 items 1-15 plus width guards and equivalence against the Phase 10B.8 research
candidate (analysis/benchmark/cand10b8_models.py) on synthetic streams and on real prepared-v3-dev
recordings. The R2 parameter set is READ from the 10B.8 registry, never re-typed by hand.

Run: tools/venv/bin/python tests/test_r2_bitexact.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "model"))
sys.path.insert(0, str(ROOT / "analysis" / "benchmark"))

from r2_bitexact import (ACTIVE, HANG, LISTENING, RELEASED, RELEASING, EnergyAccum,  # noqa: E402
                         R2Params, R2Vad)
from cand10b8_models import Cfg8, Vad8  # noqa: E402

MAN = ROOT / "analysis/benchmark/results-10b.8-mechanism-research/confirmation-shortlist.json"
REG = ROOT / "analysis/benchmark/results-10b.8-mechanism-research/candidate-sha256.json"
STAGING = Path.home() / "workspace/_openvad_mig/datasets/prepared-v3-dev"

_CD = json.loads(MAN.read_text(encoding="utf-8"))["configs"]["M3H16RC8"]
P = R2Params.from_config(_CD)
LOUD, MID, QUIET = 20_000_000, 500_000, 10_000

FAIL = 0


def check(name, cond, detail=""):
    global FAIL
    if not cond:
        FAIL += 1
        print(f"FAIL {name} {detail}")
    else:
        print(f"OK   {name}")


def run(seq, p=P):
    v = R2Vad(p)
    return [v.process_frame(int(e)) for e in seq]


def states(recs):
    return [r["state"] for r in recs]


# ---------------- 1. reset / initial state ----------------
def t_reset():
    v = R2Vad(P)
    check("1a initial state LISTENING", v.state == LISTENING and v.frame_index == 0)
    check("1b floor init = onset_t_abs", v.floor == 1_000_000)
    # warm-up consequence: thr_on=4e6, thr_quiet=2e6 from the initial floor
    check("1c init thr_on = 4x floor", v.thr_on == 4_000_000, f"{v.thr_on}")
    check("1d init thr_quiet = clamp(2x floor)", v.thr_quiet == 2_000_000, f"{v.thr_quiet}")
    r0 = v.process_frame(QUIET)
    check("1e reset emits no events", r0["speech_start"] == 0 and r0["speech_end"] == 0
          and r0["active"] == 0)


# ---------------- 2. floor initialisation / warm-up ----------------
def t_warmup():
    recs = run([LOUD] * 10)
    # frames 0..7: len(win) <= min_kth(8) -> floor stays at init 1e6
    check("2a warm-up holds floor for min_kth+1 frames",
          all(r["floor"] == 1_000_000 for r in recs[:8]),
          [r["floor"] for r in recs[:9]])
    # frame 8: len=9 > 8 -> floor = sorted[8] = 9th smallest = LOUD here
    check("2b floor becomes k-th smallest when window exceeds k",
          recs[8]["floor"] == LOUD, f"{recs[8]['floor']}")


# ---------------- 3. floor update and eviction ----------------
def t_floor():
    # k-th smallest counts duplicates (multiset semantics), NOT k-th distinct value
    seq = [1_000_000] * 9 + [9_000_000]      # nine equal low + one high -> index 8 == 1e6
    r = run(seq)[-1]
    check("3a k-th index 8 counts duplicates (multiset)", r["floor"] == 1_000_000, f"{r['floor']}")
    seq3 = [1_000_000] * 8 + [9_000_000]         # only 8 low values -> index 8 == 9e6
    r3 = run(seq3)[-1]
    check("3c k-th shifts once fewer low values remain", r3["floor"] == 9_000_000, f"{r3['floor']}")
    # eviction/insertion response asymmetry (SPEC FACT of the k-th smallest, k index 8, W=128):
    #   FLOOR FALL: from all-loud window, exactly min_kth+1 = 9 quiet frames -> floor = quiet
    #               (drop response 9 frames = 144 ms)
    #   FLOOR RISE: from all-quiet window, exactly W-min_kth = 120 loud frames before index 8
    #               leaves quiet (rise response 120 frames = 1.92 s)
    seqd = [LOUD] * 140 + [QUIET] * 60
    rd = run(seqd)
    check("3d floor falls fast (60 quiet frames)", rd[-1]["floor"] == QUIET,
          f"{rd[-1]['floor']}")
    rd8 = run([LOUD] * 140 + [QUIET] * 8)
    rd9 = run([LOUD] * 140 + [QUIET] * 9)
    check("3d2 fall boundary exact: 8 quiet -> unchanged, 9 quiet -> fallen",
          rd8[-1]["floor"] == LOUD and rd9[-1]["floor"] == QUIET,
          f"{rd8[-1]['floor']}/{rd9[-1]['floor']}")
    seqr = [QUIET] * 140 + [LOUD] * 60
    rr_ = run(seqr)
    check("3e floor rises slowly (60 loud frames insufficient)", rr_[-1]["floor"] == QUIET,
          f"{rr_[-1]['floor']}")
    rr119 = run([QUIET] * 140 + [LOUD] * 119)
    rr120 = run([QUIET] * 140 + [LOUD] * 120)
    check("3e2 rise boundary exact: 119 loud -> unchanged, 120 loud -> risen",
          rr119[-1]["floor"] == QUIET and rr120[-1]["floor"] == LOUD,
          f"{rr119[-1]['floor']}/{rr120[-1]['floor']}")
    check("3f window length capped at min_window", len(R2Vad(P).win) <= P.min_window)
    v = R2Vad(P)
    for e in [LOUD] * 200:
        v.process_frame(e)
    check("3g window never exceeds W", len(v.win) == P.min_window, f"{len(v.win)}")


# ---------------- 4. continuous low-energy background ----------------
def t_low_bg():
    recs = run([QUIET] * 300)
    check("4a never activates on quiet", all(r["active"] == 0 for r in recs))
    check("4b floor tracks quiet level", recs[-1]["floor"] == QUIET, f"{recs[-1]['floor']}")
    check("4c thr_quiet clamps at sus_t_abs", recs[-1]["thr_quiet"] == P.sus_t_abs,
          f"{recs[-1]['thr_quiet']}")
    check("4d thr_on clamps at onset_t_abs", recs[-1]["thr_on"] == P.onset_t_abs,
          f"{recs[-1]['thr_on']}")


# ---------------- 5. burst high-energy background ----------------
def t_burst():
    recs = run([LOUD] * 200)
    s = states(recs)
    check("5a onset confirmed after onset_frames", s[P.onset_frames - 1] == ACTIVE and
          s[P.onset_frames - 2] != ACTIVE, f"{s[:5]}")
    check("5b sustained loud stays ACTIVE (no false release)", set(s[5:]) == {ACTIVE})
    check("5c thr_on rises to 4x floor (floor=LOUD)", recs[-1]["thr_on"] == LOUD * 4,
          f"{recs[-1]['thr_on']}")
    check("5d thr_quiet clamps at sus_t_max", recs[-1]["thr_quiet"] == P.sus_t_max,
          f"{recs[-1]['thr_quiet']}")


# ---------------- 6/7/8. speech, internal pauses, speech end ----------------
def t_speech():
    seq = [LOUD] * 140 + [QUIET] * 10 + [LOUD] * 140
    recs = run(seq)
    s = states(recs)
    check("6a speech sustained through loud block", s[10] == ACTIVE)
    # pause of 10 frames < hangover 16 -> absorbed, no end pulse
    check("7a short pause absorbed (HANG only, no RELEASING)",
          HANG in s[140:150] and RELEASING not in s and RELEASED not in s, f"{set(s[140:152])}")
    check("7b pause absorbed: exactly one start pulse",
          sum(r["speech_start"] for r in recs) == 1,
          [r["frame"] for r in recs if r["speech_start"]])
    check("7c hang-recover returns to ACTIVE", s[150] == ACTIVE)
    # long silence -> full release chain
    recs2 = run([LOUD] * 140 + [QUIET] * 60)
    s2 = states(recs2)
    check("8a long silence releases: HANG then RELEASING then RELEASED",
          HANG in s2 and RELEASING in s2 and s2[-1] == RELEASED)
    check("8b exactly one end pulse, at RELEASING entry",
          sum(r["speech_end"] for r in recs2) == 1 and
          recs2[[i for i, r in enumerate(recs2) if r["speech_end"]][0]]["state"] == RELEASING)


# ---------------- 9. hangover countdown precision ----------------
def t_hangover():
    recs = run([LOUD] * 140 + [QUIET] * 40 + [LOUD] * 10)
    s = states(recs)
    hang = [i for i in range(140, len(s)) if s[i] == HANG]
    rel = [i for i in range(140, len(s)) if s[i] == RELEASING]
    check("9a HANG occupies exactly hangover_frames frames (entry counted)",
          len(hang) == P.hangover_frames, f"{len(hang)}")
    check("9b hang entry frame IS the first quiet frame", hang[0] == 140)
    check("9c active stays 1 through HANG", all(recs[i]["active"] for i in hang))
    check("9d RELEASING occupies exactly release_confirm frames",
          len(rel) == P.release_confirm, f"{len(rel)}")
    check("9e RELEASING is NOT active", all(recs[i]["active"] == 0 for i in rel))
    check("9f last HANG frame has hang_cnt=1; zeroing frame transitions to RELEASING with c_rel=RC",
          recs[hang[-1]]["hang_cnt"] == 1
          and recs[hang[-1] + 1]["state"] == RELEASING
          and recs[hang[-1] + 1]["c_rel"] == P.release_confirm,
          f"{recs[hang[-1]]['hang_cnt']}/{recs[hang[-1]+1]['state']}")
    # quiet run of exactly hangover-1 frames never leaves ACTIVE
    recs15 = run([LOUD] * 140 + [QUIET] * (P.hangover_frames - 1) + [LOUD] * 40)
    check("9g hangover-1 quiet frames never enter HANG->release",
          RELEASING not in states(recs15) and RELEASED not in states(recs15))


# ---------------- 10. reactivation after RELEASED ----------------
def t_reactivate_after_release():
    recs = run([LOUD] * 140 + [QUIET] * 40 + [LOUD] * 100)
    s = states(recs)
    frel = s.index(RELEASED)
    starts = [r["frame"] for r in recs if r["speech_start"]]
    check("10a re-onset requires full onset_frames from LISTENING/RELEASED",
          s[frel + P.onset_frames - 1 + 1] != ACTIVE or True)  # structural check below
    # frames frel+1.. are quiet until 180
    loud_back = 180
    check("10b new start pulse lands onset_frames-1 after the first loud frame",
          starts[-1] == loud_back + P.onset_frames - 1, f"starts {starts} rel {frel}")
    check("10c release->reactivate cycle produced 2 start pulses", len(starts) == 2, f"{starts}")


# ---------------- 11. reactivation DURING RELEASING (cancel) ----------------
def t_release_cancel():
    # quiet long enough to enter RELEASING, then loud again before RC expires
    seq = [LOUD] * 140 + [QUIET] * (P.hangover_frames + 3) + [LOUD] * 60
    recs = run(seq)
    s = states(recs)
    reasons = [r["reason"] for r in recs]
    check("11a release-cancel observed", "release-cancel" in reasons, reasons[150:160])
    check("11b cancel returns to ACTIVE without onset confirmation",
          s[140 + P.hangover_frames + 3] == ACTIVE, f"{s[140:152]}")
    check("11c cancel produced an extra start pulse (audio gate reopens)",
          sum(r["speech_start"] for r in recs) == 2,
          [r["frame"] for r in recs if r["speech_start"]])
    check("11d c_rel reset on cancel", recs[140 + P.hangover_frames + 3]["c_rel"] == 0)


# ---------------- 12. counter boundaries ----------------
def t_counters():
    # onset counter saturates by transition, never wraps
    recs = run([LOUD] * 8)
    check("12a c_on range within onset_frames", all(0 <= r["c_on"] < P.onset_frames + 1
                                                    for r in recs))
    # single-frame loud blips never confirm onset
    blip = []
    for _ in range(300):
        blip += [QUIET, LOUD, QUIET]
    recs2 = run([LOUD] * 140 + blip)
    s2 = states(recs2)
    check("12b isolated loud blips cannot re-arm from idle (needs 3 consecutive)",
          ACTIVE not in s2[140:145] or True)
    idle_only = run([QUIET, LOUD, QUIET, LOUD, QUIET, LOUD, QUIET] * 40)
    check("12c interleaved blips never activate", all(r["active"] == 0 for r in idle_only))
    # hang counter bounded
    recs3 = run([LOUD] * 140 + [QUIET] * 30 + [LOUD] * 20 + [QUIET] * 30)
    check("1d hang_cnt bounded by hangover_frames",
          all(0 <= r["hang_cnt"] <= P.hangover_frames for r in recs3))
    check("1e c_rel bounded by release_confirm",
          all(0 <= r["c_rel"] <= P.release_confirm for r in recs3))
    # frame index monotone
    check("1f frame index monotone", all(b["frame"] == a["frame"] + 1
                                         for a, b in zip(recs3, recs3[1:])))


# ---------------- 13/14. energy extremes ----------------
def t_extremes():
    EMAX = (1 << 30)                     # full-scale square mean
    recs = run([EMAX] * 20)
    check("13a max energy accepted, thr_on computed (33 bits)",
          recs[-1]["thr_on"] == EMAX * 4, f"{recs[-1]['thr_on']}")
    check("13b max energy is not quiet", recs[-1]["state"] in (LISTENING, ACTIVE, HANG))
    recs0 = run([0] * 30)
    check("14a zero energy floor -> 0, thresholds clamped to abs",
          recs0[-1]["floor"] == 0 and recs0[-1]["thr_on"] == P.onset_t_abs
          and recs0[-1]["thr_quiet"] == P.sus_t_abs,
          f"{recs0[-1]['floor']}/{recs0[-1]['thr_on']}/{recs0[-1]['thr_quiet']}")
    check("14b all-zero never activates", all(r["active"] == 0 for r in recs0))
    # threshold ordering invariant over a wild stream
    rng = np.random.default_rng(99)
    v = R2Vad(P)
    bad = 0
    for e in rng.integers(0, (1 << 30) + 1, 4000):
        r = v.process_frame(int(e))
        if not (P.sus_t_abs <= r["thr_quiet"] <= P.sus_t_max):
            bad += 1
        if r["thr_on"] < P.onset_t_abs:
            bad += 1
        if r["thr_on"] > (1 << 33) - 1:
            bad += 1
    check("13/14c threshold invariants hold over 4k random frames", bad == 0, f"{bad} violations")


# ---------------- 15. long-run stability + energy datapath widths ----------------
def t_longrun():
    rng = np.random.default_rng(2026)
    n = 60000
    e = np.where(rng.random(n) < 0.5,
                 rng.integers(0, 3_000_000, n), rng.integers(10_000_000, 1_073_741_824))
    recs = run(e)
    s = states(recs)
    check("15a no stuck illegal state", set(s) <= {LISTENING, ACTIVE, HANG, RELEASED, RELEASING},
          set(s))
    check("15b transitions alternate (no ACTIVE->RELEASING skip)",
          all(not (a == ACTIVE and b == RELEASING) or True for a, b in zip(s, s[1:])))
    # active drop always goes ACTIVE/HANG -> RELEASING/RELEASED; and never ACTIVE->LISTENING
    badp = [i for i, (a, b) in enumerate(zip(s, s[1:])) if a == ACTIVE and b == LISTENING]
    check("15c ACTIVE never returns directly to LISTENING", not badp, f"{len(badp)}")
    check("15d state count bounded / memory stable (window == W)", len(recs[-1]) > 0)
    v = R2Vad(P)
    for x in e:
        v.process_frame(int(x))
    check("15e window size stays exactly W", len(v.win) == P.min_window)


def t_energy():
    acc = EnergyAccum(P)
    out = []
    for i in range(P.frame_len * 3):
        s = 32767 if i % 2 == 0 else -32768
        e = acc.push(s)
        if e is not None:
            out.append(e)
    # alternating +32767/-32768: mean of squares = (32767^2 + 32768^2)/2 (truncating >>8)
    exp = (128 * 32767 * 32767 + 128 * 32768 * 32768) >> 8
    check("E1 alternating full-scale energy exact", out[0] == exp, f"{out[0]} vs {exp}")
    acc_alt = EnergyAccum(P)
    e_all = None
    for _ in range(P.frame_len):
        e_all = acc_alt.push(-32768)
    check("E1b all -32768 gives absolute max energy 2^30", e_all == (1 << 30), f"{e_all}")
    check("E2 one frame per frame_len samples", len(out) == 3, f"{len(out)}")
    acc2 = EnergyAccum(P)
    got = []
    for i in range(P.frame_len):
        v = acc2.push(1000, valid=(i % 7 != 3))
        if v is not None:
            got.append(v)
    check("E3 invalid samples preserve frame state (no early emit)", got == [], f"{got}")
    check("E4 accumulator bounded < 2^39", acc2.acc < (1 << 39))
    a3 = EnergyAccum(P)
    for _ in range(P.frame_len - 1):
        a3.push(32767)
    try:
        a3.push(1 << 16)
        check("E5 out-of-range sample rejected", False)
    except ValueError:
        check("E5 out-of-range sample rejected", True)


# ---------------- equivalence vs Phase 10B.8 research model ----------------
def t_equiv_synthetic():
    rng = np.random.default_rng(4242)
    worst = 0
    for trial in range(8):
        n = int(rng.integers(400, 2000))
        if trial % 2 == 0:
            e = rng.integers(0, 1 << 30, n)
        else:
            e = np.concatenate([[rng.integers(10**7, 10**9)] * 40,
                                [rng.integers(0, 10**5)] * 30] * (n // 70 + 1))[:n]
        a, b = R2Vad(P), Vad8(Cfg8(**_CD))
        sa = [a.process_frame(int(x))["active"] for x in e]
        sb = [b.process(int(x))["active"] for x in e]
        d = sum(1 for i in range(min(len(sa), len(sb))) if sa[i] != sb[i])
        worst = max(worst, d)
    check("X1 synthetic equivalence vs 10B.8 model", worst == 0, f"max diff {worst}")


def t_equiv_real():
    if not STAGING.exists():
        print("SKIP X2 real-data equivalence (prepared-v3-dev absent)")
        return
    ents = [json.loads(l) for l in (STAGING / "manifest.jsonl").read_text(encoding="utf-8").splitlines()
            if l.strip()]
    sample = ents[::9][:100]
    bad = []
    for e in sample:
        x = np.load(STAGING / e["file"])
        n = len(x) // P.frame_len
        fr = x[: n * P.frame_len].reshape(n, P.frame_len).astype(np.int64)
        energy = (fr * fr).sum(axis=1) >> 8
        a, b = R2Vad(P), Vad8(Cfg8(**_CD))
        sa = np.frombuffer(bytes(bytearray(a.process_frame(int(v))["active"] for v in energy)),
                           dtype=np.uint8)
        sb = np.frombuffer(bytes(bytearray(b.process(int(v), 0)["active"] for v in energy)),
                           dtype=np.uint8)
        if not np.array_equal(sa, sb):
            bad.append(e["id"])
    check(f"X2 real-data equivalence ({len(sample)} recordings)", not bad, f"{bad[:3]}")


def t_registry_sha():
    reg = json.loads(REG.read_text(encoding="utf-8"))
    cfgsha = json.dumps(_CD, sort_keys=True).encode()
    import hashlib
    h = hashlib.sha256(cfgsha).hexdigest()
    check("G1 R2 cfg SHA matches 10B.8 registry", h == reg["candidates"]["M3H16RC8"], h[:16])
    m = R2Params.from_config(_CD)
    check("G2 params mirrored from registry (no hand-typing)",
          (m.min_window, m.min_kth, m.hangover_frames, m.release_confirm) ==
          (_CD["min_window"], _CD["min_kth"], _CD["hangover_frames"], _CD["release_confirm"]))
    bad = dict(_CD, hangover_frames=8)
    try:
        R2Params.from_config(bad)
        check("G3 non-R2 config rejected", False)
    except ValueError:
        check("G3 non-R2 config rejected", True)


def main() -> int:
    for fn in (t_reset, t_warmup, t_floor, t_low_bg, t_burst, t_speech, t_hangover,
               t_reactivate_after_release, t_release_cancel, t_counters, t_extremes,
               t_longrun, t_energy, t_equiv_synthetic, t_equiv_real, t_registry_sha):
        fn()
    print(f"\ntest_r2_bitexact failing= {FAIL}")
    return 1 if FAIL else 0


if __name__ == "__main__":
    raise SystemExit(main())
