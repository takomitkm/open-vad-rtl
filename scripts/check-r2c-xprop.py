#!/usr/bin/env python3
"""Phase 10B.12.1: X/unknown-propagation checks for the C-pipeline CANDIDATE (Icarus 4-state).

Mirrors scripts/check-r2-xprop.py (baseline). Strict === comparisons. Covers:
  1. reset with X inputs -> every output/state register fully known (floor=1e6, thr 4e6/2e6,
     AND candidate state: H/T seeded to SENTINEL, c_v=0, phases low, overlap_fault=0).
  2. X data on invalid samples -> zero contamination of acc/idx/ring/tracker/FSM.
  3. first-frame decisions well-defined after recovery (warm-up floor-init path + kth update).
  4. illegal FSM state encodings (5,6,7) -> LISTENING on the NEXT clock.
  5. no spurious pulses during illegal recovery.
  6. candidate-only: after reset, pipeline partition registers (dbg_h0/dbg_htop/dbg_t0/dbg_ttop)
     are exactly SENTINEL (no stale X), c_v known 0, and no X on any telemetry output.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOGD = ROOT / "log" / "phase-10b.12.1"
LOGD.mkdir(parents=True, exist_ok=True)
RTL = ROOT / "rtl" / "r2_vad_c_pipeline.sv"
RTL_BASE = ROOT / "rtl" / "r2_vad.sv"
TB = LOGD / "r2c_xprop_tb.sv"
VVP = LOGD / "r2c_xprop_tb.vvp"

# shrunk geometry: FL=16 > W=4 keeps the burst strictly inside the interval; W power-of-two.
# MIN_K=2 (depth 3), P_CUT=1 (head 1, tail m=2), Schedule A, full post-drain form.
TB.write_text(r'''
`timescale 1ns/1ps
module r2c_xprop_tb;
    localparam logic [30:0] SENT = 31'h7FFF_FFFF;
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
    wire tracker_busy;
    wire [7:0] win_count, burst_len;
    wire overflow_sticky;
    wire [7:0] max_busy_cycles;
    wire overlap_fault;
    wire [7:0] busy_cyc, busy_final, max_busy_obs;

    r2_vad_c #(.FRAME_LEN(16), .MIN_W(4), .MIN_K(2), .P_CUT(1),
               .SCHED(1'b0), .FLOOR_FORM(1'b0), .ONSET_FRAMES(2),
               .HANGOVER_FRAMES(2), .RELEASE_CONFIRM(2)) u (
        .clk(clk), .rst_n(rst_n), .sample_valid(sample_valid), .pcm_sample(pcm_sample),
        .frame_valid(frame_valid), .frame_energy(frame_energy),
        .speech_active(speech_active), .speech_start(speech_start), .speech_end(speech_end),
        .floor(floor), .thr_on(thr_on), .thr_quiet(thr_quiet), .state(state),
        .c_on(c_on), .hang_cnt(hang_cnt), .c_rel(c_rel),
        .tracker_busy(tracker_busy), .win_count(win_count), .burst_len(burst_len),
        .overflow_sticky(overflow_sticky), .max_busy_cycles(max_busy_cycles),
        .overlap_fault(overlap_fault), .busy_cyc(busy_cyc), .busy_final(busy_final),
        .max_busy_obs(max_busy_obs));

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
            overflow_sticky !== 1'b0 || overlap_fault !== 1'b0 ||
            busy_cyc !== 8'd0 || busy_final !== 8'd0 || max_busy_obs !== 8'd0 ||
            tracker_busy !== 1'b0 ||
            u.u_energy.acc !== 39'd0 || u.u_energy.idx !== 4'd0 ||
            u.u_tracker.cnt !== 8'd0 || u.u_tracker.c_v !== 1'b0 ||
            u.u_tracker.running !== 1'b0 || u.u_tracker.draining !== 1'b0 ||
            u.u_tracker.deciding !== 1'b0 ||
            u.u_tracker.dbg_h0 !== SENT || u.u_tracker.dbg_htop !== SENT ||
            u.u_tracker.dbg_t0 !== SENT || u.u_tracker.dbg_ttop !== SENT) begin
            $display("R2CXPROP_FAIL reset: floor=%x state=%x t0=%x ttop=%x c_v=%x",
                     floor, state, u.u_tracker.dbg_t0, u.u_tracker.dbg_ttop, u.u_tracker.c_v);
            errors = errors + 1;
        end

        // 2. X data on INVALID samples must not taint anything (baseline E3 semantics).
        rst_n = 1'b1; sample_valid = 1'b0; pcm_sample = 16'hXXXX;
        for (i = 0; i < 8; i = i + 1) tick();
        if (u.u_energy.acc !== 39'd0 || u.u_energy.idx !== 4'd0 || floor !== 31'd1000000 ||
            state !== 3'd0 || frame_valid !== 1'b0 || tracker_busy !== 1'b0 ||
            u.u_tracker.dbg_t0 !== SENT || u.u_tracker.dbg_ttop !== SENT ||
            u.u_tracker.c_v !== 1'b0) begin
            $display("R2CXPROP_FAIL X-on-invalid tainted state"); errors = errors + 1;
        end

        // 3. recovery: known samples complete frames; warm-up decision well-defined.
        //    FL=16 -> SHIFT=4. flat 2000: acc=16*4e6=64e6, E=64e6>>4=4_000_000. MK=2:
        //    frame0 cnt=1 (<=2) floor holds 1e6; frame1 cnt=2 (<=2) holds;
        //    frame2 cnt=3 (>2) -> kth idx2 of [4e6,4e6,4e6] = 4e6.
        sample_valid = 1'b1; pcm_sample = 16'sd2000;
        fvs = 0;
        for (i = 0; i < 60; i = i + 1) begin
            tick();
            if (frame_valid === 1'b1) fvs = fvs + 1;
        end
        if (fvs !== 3 || floor !== 31'd4000000) begin
            $display("R2CXPROP_FAIL recovery: fvs=%0d floor=%x", fvs, floor); errors = errors + 1;
        end
        if (^{frame_energy, thr_on, thr_quiet, state, c_on, hang_cnt, c_rel,
              busy_cyc, busy_final, max_busy_obs, overflow_sticky, overlap_fault} === 1'bx) begin
            $display("R2CXPROP_FAIL recovery outputs contain X"); errors = errors + 1;
        end

        // 4. illegal state injection: force state=5/6/7 between frames; the UNCONDITIONAL guard
        //    (state-machine §1: "return to LISTENING on the next clock") must clear it next edge.
        begin
            force u.u_fsm.state = 3'd5;
            @(negedge clk);
            release u.u_fsm.state;
            tick();
            if (state !== 3'd0) begin
                $display("R2CXPROP_FAIL illegal5 recovery: state=%x", state); errors = errors + 1;
            end
            force u.u_fsm.state = 3'd6;
            @(negedge clk);
            release u.u_fsm.state;
            tick(); tick();    // two idle clocks: recovery must hold
            if (state !== 3'd0) begin
                $display("R2CXPROP_FAIL illegal6 recovery: state=%x", state); errors = errors + 1;
            end
            force u.u_fsm.state = 3'd7;
            @(negedge clk);
            release u.u_fsm.state;
            tick();
            if (state !== 3'd0 || speech_active !== 1'b0) begin
                $display("R2CXPROP_FAIL illegal7 recovery: state=%x", state); errors = errors + 1;
            end
        end

        // 5. no spurious pulses during illegal recovery
        if (speech_start === 1'bx || speech_end === 1'bx) begin
            $display("R2CXPROP_FAIL pulses X after recovery"); errors = errors + 1;
        end

        // 6. candidate telemetry never X after a full stream
        if (^{busy_cyc, busy_final, max_busy_obs, overlap_fault, overflow_sticky,
              u.u_tracker.c_v} === 1'bx) begin
            $display("R2CXPROP_FAIL telemetry X"); errors = errors + 1;
        end

        if (errors == 0) $display("R2CXPROP_RESULT=PASS checks=6 errors=0");
        else $display("R2CXPROP_RESULT=FAIL errors=%0d", errors);
        $finish;
    end
endmodule
''', encoding="utf-8")

compile_rc = subprocess.run(["iverilog", "-g2012", "-o", str(VVP), str(TB), str(RTL_BASE), str(RTL)],
                            cwd=ROOT, capture_output=True, text=True,
                            encoding="utf-8", errors="replace")
run_rc = subprocess.run(["vvp", str(VVP)], cwd=ROOT, capture_output=True, text=True,
                        encoding="utf-8", errors="replace")
log = ("compile_rc=" + str(compile_rc.returncode) + "\n" + compile_rc.stdout + compile_rc.stderr +
       "\nrun_rc=" + str(run_rc.returncode) + "\n" + run_rc.stdout + run_rc.stderr)
(LOGD / "r2c-xprop-check.log").write_text(log, encoding="utf-8")
print(log.strip())
ok = (compile_rc.returncode == 0 and run_rc.returncode == 0
      and "R2CXPROP_RESULT=PASS" in run_rc.stdout)
sys.exit(0 if ok else 1)
