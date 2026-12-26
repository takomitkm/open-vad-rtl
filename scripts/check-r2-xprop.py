#!/usr/bin/env python3
"""Phase 10B.10 Layer-5: X/unknown-propagation checks for rtl/r2_vad (Icarus 4-state).

Same class of checks as scripts/check-xprop.py for the baseline (strict === comparisons;
simulation-level, not formal X-propagation). Covers:
  1. reset with X inputs  -> every output/state register fully known (floor=1e6, thr 4e6/2e6).
  2. X data on invalid samples -> zero contamination of acc/idx/ring/FSM.
  3. first-frame decisions well-defined after recovery (warm-up floor-init path + kth update).
  4. illegal state encodings (5,6,7) -> LISTENING on the NEXT clock (state-machine §1 guard),
     including across the frame idle gap (guard not step-gated).
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOGD = ROOT / "log" / "phase-10b.10"
LOGD.mkdir(parents=True, exist_ok=True)
RTL = ROOT / "rtl" / "r2_vad.sv"
TB = LOGD / "r2_xprop_tb.sv"
VVP = LOGD / "r2_xprop_tb.vvp"

TB.write_text(r'''
`timescale 1ns/1ps
module r2_xprop_tb;
    logic clk = 1'b0;
    logic rst_n = 1'b0;
    logic sample_valid = 1'b0;
    logic signed [15:0] pcm_sample = 16'hXXXX;
    wire frame_valid;
    wire [30:0] frame_energy;
    wire speech_active, speech_start, speech_end;
    wire [30:0] floor;
    wire [32:0] thr_on;
    wire [23:0] thr_quiet;
    wire [2:0] state;
    wire [1:0] c_on;
    wire [4:0] hang_cnt;
    wire [3:0] c_rel;
    wire tracker_busy, overflow_sticky;
    wire [7:0] win_count, burst_len, max_busy_cycles;

    // shrunk geometry (FL=16 > W=4 keeps the burst strictly inside the interval; W must be
    // a power of two per the r2_tracker parameter contract)
    r2_vad #(.FRAME_LEN(16), .MIN_W(4), .MIN_K(1), .ONSET_FRAMES(2),
             .HANGOVER_FRAMES(2), .RELEASE_CONFIRM(2)) u (
        .clk(clk), .rst_n(rst_n), .sample_valid(sample_valid), .pcm_sample(pcm_sample),
        .frame_valid(frame_valid), .frame_energy(frame_energy),
        .speech_active(speech_active), .speech_start(speech_start), .speech_end(speech_end),
        .floor(floor), .thr_on(thr_on), .thr_quiet(thr_quiet), .state(state),
        .c_on(c_on), .hang_cnt(hang_cnt), .c_rel(c_rel),
        .tracker_busy(tracker_busy), .win_count(win_count), .burst_len(burst_len),
        .overflow_sticky(overflow_sticky), .max_busy_cycles(max_busy_cycles));

    always #5 clk = ~clk;
    integer errors = 0;
    integer i;
    integer fvs;

    task tick;
        begin
            #1;
            @(posedge clk);
            #1;
        end
    endtask

    initial begin
        // 1. reset with X inputs: all outputs and key internals must be fully known.
        rst_n = 1'b0; sample_valid = 1'bX; pcm_sample = 16'hXXXX;
        tick(); tick();
        if (frame_valid !== 1'b0 || speech_active !== 1'b0 ||
            speech_start !== 1'b0 || speech_end !== 1'b0 ||
            floor !== 31'd1000000 || thr_on !== 33'd4000000 || thr_quiet !== 24'd2000000 ||
            state !== 3'd0 || c_on !== 2'd0 || hang_cnt !== 5'd0 || c_rel !== 4'd0 ||
            overflow_sticky !== 1'b0 || u.u_energy.acc !== 39'd0 ||
            u.u_energy.idx !== 4'd0 || u.u_tracker.cnt !== 8'd0) begin
            $display("R2XPROP_FAIL reset outputs/inputs: floor=%x thr=%x state=%x", floor, thr_on, state);
            errors = errors + 1;
        end

        // 2. X data on INVALID samples must not taint anything (baseline E3 semantics).
        rst_n = 1'b1; sample_valid = 1'b0; pcm_sample = 16'hXXXX;
        for (i = 0; i < 8; i = i + 1) tick();
        if (u.u_energy.acc !== 39'd0 || u.u_energy.idx !== 4'd0 || floor !== 31'd1000000 ||
            state !== 3'd0 || frame_valid !== 1'b0) begin
            $display("R2XPROP_FAIL X-on-invalid tainted state"); errors = errors + 1;
        end

        // 3. recovery: known samples complete frames; warm-up decision well-defined.
        //    FL=16 -> SHIFT=4. flat 2000: acc=16*4e6=64e6, E=64e6>>4=4_000_000. MK=1:
        //    frame0 cnt=1 (not >1) -> floor holds 1e6; frame1 cnt=2 -> kth idx1 of [4e6,4e6]=4e6.
        sample_valid = 1'b1; pcm_sample = 16'sd2000;
        fvs = 0;
        for (i = 0; i < 40; i = i + 1) begin
            tick();
            if (frame_valid === 1'b1) fvs = fvs + 1;
        end
        if (fvs !== 2 || floor !== 31'd4000000) begin
            $display("R2XPROP_FAIL recovery: fvs=%0d floor=%x", fvs, floor); errors = errors + 1;
        end
        if (^{frame_energy, thr_on, thr_quiet, state, c_on, hang_cnt, c_rel} === 1'bx) begin
            $display("R2XPROP_FAIL recovery outputs contain X"); errors = errors + 1;
        end

        // 4. illegal state injection: force state=5/6/7 between frames; the UNCONDITIONAL guard
        //    (state-machine §1: "return to LISTENING on the next clock") must clear it next edge.
        begin
            force u.u_fsm.state = 3'd5;
            @(negedge clk);
            release u.u_fsm.state;
            tick();
            if (state !== 3'd0) begin
                $display("R2XPROP_FAIL illegal5 recovery: state=%x", state); errors = errors + 1;
            end
            force u.u_fsm.state = 3'd6;
            @(negedge clk);
            release u.u_fsm.state;
            tick(); tick();    // two idle clocks: recovery must hold
            if (state !== 3'd0) begin
                $display("R2XPROP_FAIL illegal6 recovery: state=%x", state); errors = errors + 1;
            end
            force u.u_fsm.state = 3'd7;
            @(negedge clk);
            release u.u_fsm.state;
            tick();
            if (state !== 3'd0 || speech_active !== 1'b0) begin
                $display("R2XPROP_FAIL illegal7 recovery: state=%x", state); errors = errors + 1;
            end
        end

        // 5. no spurious pulses during illegal recovery
        if (speech_start === 1'bx || speech_end === 1'bx) begin
            $display("R2XPROP_FAIL pulses X after recovery"); errors = errors + 1;
        end

        if (errors == 0) $display("R2XPROP_RESULT=PASS checks=5 errors=0");
        else $display("R2XPROP_RESULT=FAIL errors=%0d", errors);
        $finish;
    end
endmodule
''', encoding="utf-8")

compile_rc = subprocess.run(["iverilog", "-g2012", "-o", str(VVP), str(TB), str(RTL)],
                            cwd=ROOT, capture_output=True, text=True,
                            encoding="utf-8", errors="replace")
run_rc = subprocess.run(["vvp", str(VVP)], cwd=ROOT, capture_output=True, text=True,
                        encoding="utf-8", errors="replace")
log = ("compile_rc=" + str(compile_rc.returncode) + "\n" + compile_rc.stdout + compile_rc.stderr +
       "\nrun_rc=" + str(run_rc.returncode) + "\n" + run_rc.stdout + run_rc.stderr)
(LOGD / "r2-xprop-check.log").write_text(log, encoding="utf-8")
print(log.strip())
ok = (compile_rc.returncode == 0 and run_rc.returncode == 0
      and "R2XPROP_RESULT=PASS" in run_rc.stdout)
sys.exit(0 if ok else 1)
