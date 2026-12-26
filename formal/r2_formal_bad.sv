// Phase 10B.10 NEGATIVE CONTROL: same harness core as r2_formal.sv but with one property that
// is FALSE (a confirmed onset pulse can never happen -> refuted as soon as the onset chain runs).
// run-r2-formal.sh REQUIRES this to fail, proving the proof flow detects violations
// (vad_formal_bad convention).
`timescale 1ns/1ps
`default_nettype none
module r2_formal_bad (input logic clk);
    localparam int unsigned FL = 8;
    localparam int unsigned MW = 4;
    localparam int unsigned MK = 1;

    logic rst_n;
    logic sample_valid;
    logic signed [15:0] pcm_sample;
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
    wire [7:0] win_count;
    wire overflow_sticky;
    wire [7:0] max_busy_cycles;

    r2_vad #(
        .FRAME_LEN(FL), .SAMPLE_W(16), .ONSET_T_ABS(1_000_000), .SUS_T_ABS(250_000),
        .SUS_T_MAX(16_000_000), .K_ON_SHIFT(2), .K_SUS_SHIFT(1),
        .MIN_W(MW), .MIN_K(MK), .ONSET_FRAMES(2), .HANGOVER_FRAMES(2), .RELEASE_CONFIRM(2)
    ) u (
        .clk(clk), .rst_n(rst_n), .sample_valid(sample_valid), .pcm_sample(pcm_sample),
        .frame_valid(frame_valid), .frame_energy(frame_energy),
        .speech_active(speech_active), .speech_start(speech_start), .speech_end(speech_end),
        .floor(floor), .thr_on(thr_on), .thr_quiet(thr_quiet), .state(state),
        .c_on(c_on), .hang_cnt(hang_cnt), .c_rel(c_rel),
        .tracker_busy(tracker_busy), .win_count(win_count), .burst_len(),
        .overflow_sticky(overflow_sticky), .max_busy_cycles(max_busy_cycles)
    );

    reg past_valid;
    initial begin
        rst_n      = 1'b0;
        past_valid = 1'b0;
    end
    always @(posedge clk) begin
        rst_n      <= 1'b1;
        past_valid <= 1'b1;
    end

    // FALSE property, refutable WITHIN the bound (the original pick "!speech_start" was vacuous
    // inside depth 24 — two confirmed onset frames on FL=8 need >24 cycles — which is exactly the
    // blind-spot this control exists to detect; a shallow-refutable false claim is the point):
    // "every completed frame has positive energy" fails on the all-zero first frame (~13 cycles).
    always @(posedge clk) begin
        if (past_valid) assert (frame_energy > 31'd0 || !frame_valid);
    end
endmodule
`default_nettype wire
