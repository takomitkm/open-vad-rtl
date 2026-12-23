// Formal harness for pcm_vad (bounded model checking with yosys-smtbmc + z3).
// The harness is a closed system: clk, sample_valid and pcm_sample are free inputs, the reset
// sequence and all previous-cycle values are held in registers that are given explicit initial
// values in an `initial` block (no reliance on $past of an uninitialized register).
// FRAME_LEN is reduced to 4 so that frames, cadence and events are all exercised within a short bound.
`timescale 1ns/1ps
`default_nettype none
module vad_adv_formal (input logic clk);
    localparam int unsigned FL = 4;

    logic rst_n;
    logic sample_valid;
    logic signed [15:0] pcm_sample;
    wire frame_valid;
    wire [30:0] frame_energy;
    wire [7:0] frame_zcr;
    wire speech_active, speech_start, speech_end;

    pcm_vad_adv #(
        .FRAME_LEN(FL), .ONSET_THRESH(1000000), .OFFSET_THRESH(250000),
        .ONSET_FRAMES(2), .OFFSET_FRAMES(2)
    ) u (
        .clk(clk), .rst_n(rst_n), .sample_valid(sample_valid), .pcm_sample(pcm_sample),
        .frame_valid(frame_valid), .frame_energy(frame_energy), .frame_zcr(frame_zcr),
        .speech_active(speech_active), .speech_start(speech_start), .speech_end(speech_end)
    );

    reg past_valid, past_valid2, p_reset, p_start, p_end, p_active, prev_sample_valid;
    reg [15:0] nacc, nacc_q;

    initial begin
        rst_n             = 1'b0;    // reset is held low in the initial state, released at the first edge
        past_valid        = 1'b0;
        past_valid2       = 1'b0;    // 0 in the initial state, so step 0 is not checked
        p_reset           = 1'b0;
        p_start           = 1'b0;
        p_end             = 1'b0;
        p_active          = 1'b0;
        prev_sample_valid = 1'b0;
        nacc              = 16'd0;
        nacc_q            = 16'd0;
    end

    always @(posedge clk) begin
        rst_n             <= 1'b1;
        past_valid        <= 1'b1;
        past_valid2       <= past_valid;
        p_reset           <= !rst_n;
        p_start           <= speech_start;
        p_end             <= speech_end;
        p_active          <= speech_active;
        prev_sample_valid <= sample_valid;
        nacc_q            <= nacc;
        if (sample_valid && rst_n) nacc <= nacc + 16'd1;   // samples accepted by the DUT (reset step excluded)
    end

    always @(posedge clk) begin
        // Step 0 is not checked at all: before the first edge the register state of the DUT is free.
        // Step 1 is checked with past_valid, and previous-cycle comparisons need one more step
        // because the tracked register holds the (still free) step-0 value until step 2.
        if (past_valid) begin
            if (p_reset) begin
                // one clock after reset was applied the detector must be idle and must not emit events
                assert (!speech_active);
                assert (!speech_start && !speech_end);
            end
            assert (!(speech_start && speech_end));        // events are mutually exclusive
            if (frame_valid) begin
                assert (prev_sample_valid);                 // a frame ends only on an accepted sample
                assert (nacc_q[1:0] == 2'b11);              // cadence: one frame every FL accepted samples
            end
            if (past_valid2) begin
                assert (!(speech_start && p_start));        // speech_start is a single-cycle pulse
                assert (!(speech_end && p_end));            // speech_end is a single-cycle pulse
                assert (!(speech_active != p_active) || speech_start || speech_end);
            end
        end
    end
endmodule
`default_nettype wire
