// Phase 10B.10 testbench wrapper: r2_tracker + r2_thrs + r2_fsm at the frame interface
// (load/load_val), outputs aligned to the registered-done cycle — same wiring as r2_vad.
// Not for synthesis; used by the cocotb differential harness (tests/test_r2_core.py).
`timescale 1ns/1ps
`default_nettype none
module r2_frame_top (
    input  logic        clk,
    input  logic        rst_n,
    input  logic        load,        // one-cycle pulse: frame energy applied
    input  logic [30:0] load_val,    // E(t)
    output logic        busy,
    output logic        done,        // registered decision pulse (burst_last_cycle+1)
    output logic [30:0] floor,       // registered (updated at the decision edge)
    output logic [32:0] thr_on,      // registered at the decision edge
    output logic [23:0] thr_quiet,   // registered at the decision edge
    output logic [2:0]  state,
    output logic        speech_active,
    output logic        speech_start,
    output logic        speech_end,
    output logic [1:0]  c_on,
    output logic [4:0]  hang_cnt,
    output logic [3:0]  c_rel,
    output logic [7:0]  win_count,
    output logic [7:0]  burst_len,
    output logic        overflow_sticky,
    output logic [7:0]  max_busy_cycles
);
    logic        decide;
    logic [30:0] floor_new;
    logic [30:0] energy_latched;
    logic [32:0] thr_on_dec;
    logic [23:0] thr_quiet_dec;

    r2_tracker #(.MIN_W(128), .MIN_K(8), .FLOOR_INIT(1_000_000)) u_tracker (
        .clk(clk), .rst_n(rst_n), .load(load), .load_val(load_val),
        .busy(busy), .decide(decide), .done(done), .floor(floor), .floor_new(floor_new),
        .win_count(win_count), .burst_len(burst_len),
        .overflow_sticky(overflow_sticky), .max_busy_cycles(max_busy_cycles));

    r2_thrs #(.ONSET_T_ABS(1_000_000), .SUS_T_ABS(250_000), .SUS_T_MAX(16_000_000),
              .K_ON_SHIFT(2), .K_SUS_SHIFT(1)) u_thrs (
        .floor(floor_new), .thr_on(thr_on_dec), .thr_quiet(thr_quiet_dec));

    r2_fsm #(.ONSET_FRAMES(3), .HANGOVER_FRAMES(16), .RELEASE_CONFIRM(8)) u_fsm (
        .clk(clk), .rst_n(rst_n), .step(decide), .energy(energy_latched),
        .thr_on(thr_on_dec), .thr_quiet(thr_quiet_dec),
        .state(state), .speech_active(speech_active),
        .speech_start(speech_start), .speech_end(speech_end),
        .c_on(c_on), .hang_cnt(hang_cnt), .c_rel(c_rel));

    always_ff @(posedge clk) begin
        if (!rst_n) energy_latched <= '0;
        else if (load) energy_latched <= load_val;
    end

    always_ff @(posedge clk) begin
        if (!rst_n) begin
            thr_on    <= 33'd4_000_000;
            thr_quiet <= 24'd2_000_000;
        end else if (decide) begin
            thr_on    <= thr_on_dec;
            thr_quiet <= thr_quiet_dec;
        end
    end
endmodule
`default_nettype wire
