// Formal harness at FRAME_LEN=64 with the same energy-attribution properties as
// formal/vad_formal_arith.sv (which uses the default FRAME_LEN=256 and needs a bound that
// exceeds the solver budget). FRAME_LEN=64 is 16x the reduced harness used for FSM properties
// and still exercises a 37-bit accumulator, so this is the largest frame length whose proof
// finishes inside the budget.
`timescale 1ns/1ps
`default_nettype none
module vad_formal_arith64 (input logic clk);
    localparam int unsigned FL = 64;
    logic rst_n;
    logic sample_valid;
    logic signed [15:0] pcm_sample;
    wire frame_valid;
    wire [30:0] frame_energy;
    wire speech_active, speech_start, speech_end;

    pcm_vad #(.FRAME_LEN(FL), .ONSET_THRESH(1000000), .OFFSET_THRESH(250000),
              .ONSET_FRAMES(1), .OFFSET_FRAMES(1)) u (
        .clk(clk), .rst_n(rst_n), .sample_valid(sample_valid), .pcm_sample(pcm_sample),
        .frame_valid(frame_valid), .frame_energy(frame_energy),
        .speech_active(speech_active), .speech_start(speech_start), .speech_end(speech_end)
    );

    reg past_valid, past_valid2, p_reset, p_start, p_end, prev_valid;
    reg [6:0] nacc, nacc_q;        // accepted samples since reset (no wrap within the bound)
    reg [36:0] ref_acc;            // independent reference sum of squares (SQ_W + SHIFT = 37)
    reg [30:0] ref_energy;
    wire [30:0] sq;
    wire [36:0] ref_sum;

    assign sq      = pcm_sample * pcm_sample;
    assign ref_sum = ref_acc + {6'b0, sq};

    initial begin
        rst_n = 1'b0; past_valid = 1'b0; past_valid2 = 1'b0; p_reset = 1'b0;
        p_start = 1'b0; p_end = 1'b0; prev_valid = 1'b0;
        nacc = 7'd0; nacc_q = 7'd0; ref_acc = 37'd0; ref_energy = 31'd0;
    end

    always @(posedge clk) begin
        rst_n <= 1'b1; past_valid <= 1'b1; past_valid2 <= past_valid;
        p_reset <= !rst_n; p_start <= speech_start; p_end <= speech_end; prev_valid <= sample_valid;
        nacc_q <= nacc;
        if (sample_valid && rst_n) begin
            nacc <= nacc + 7'd1;
            if (nacc_q[5:0] == 6'h3F) begin
                ref_energy <= ref_sum[36:6];
                ref_acc    <= 37'd0;
            end else begin
                ref_acc <= ref_sum;
            end
        end
    end

    always @(posedge clk) begin
        if (past_valid) begin
            if (p_reset) begin
                assert (!speech_active);
                assert (!speech_start && !speech_end);
            end
            assert (!(speech_start && speech_end));
            if (frame_valid) begin
                assert (sample_valid);   // a frame closes only on a cycle that accepts a sample
                // Frame cadence is proved by formal/vad_formal.sv (FL=4); here the accepted
                // sample count is only used to build the reference energy.
                assert (frame_energy == ref_energy);
            end
            if (past_valid2) begin
                assert (!(speech_start && p_start));
                assert (!(speech_end && p_end));
            end
        end
    end
endmodule
`default_nettype none
