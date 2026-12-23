// Formal harness at the DEFAULT frame length (FRAME_LEN=256), simplified properties.
// Purpose: check that frame energy is attributed to the frame that frame_valid marks, using an
// independent reference accumulator inside the harness, and that the first frame closes exactly
// after 256 accepted samples. Bounded model checking only (yosys-smtbmc + z3).
`timescale 1ns/1ps
`default_nettype none
module vad_formal_arith (input logic clk);
    localparam int unsigned FL = 256;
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
    reg [8:0] nacc, nacc_q;        // accepted samples since reset (9 bits: no wrap within the bound)
    reg [38:0] ref_acc;            // independent reference sum of squares
    reg [30:0] ref_energy;         // independent reference mean square
    wire [30:0] sq;
    wire [38:0] ref_sum;

    assign sq      = pcm_sample * pcm_sample;      // 16x16 signed product, low 31 bits (<= 2^30)
    assign ref_sum = ref_acc + {8'b0, sq};

    initial begin
        rst_n      = 1'b0;
        past_valid = 1'b0;
        past_valid2 = 1'b0;
        p_reset    = 1'b0;
        p_start    = 1'b0;
        p_end      = 1'b0;
        prev_valid = 1'b0;
        nacc       = 9'd0;
        nacc_q     = 9'd0;
        ref_acc    = 39'd0;
        ref_energy = 31'd0;
    end

    always @(posedge clk) begin
        rst_n      <= 1'b1;
        past_valid <= 1'b1;
        past_valid2 <= past_valid;
        p_reset    <= !rst_n;
        p_start    <= speech_start;
        p_end      <= speech_end;
        prev_valid <= sample_valid;
        nacc_q     <= nacc;
        if (sample_valid && rst_n) begin
            nacc <= nacc + 9'd1;
            if (nacc_q[7:0] == 8'hFF) begin        // this accepted sample closes the frame
                ref_energy <= ref_sum[38:8];
                ref_acc    <= 39'd0;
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
                assert (prev_valid);                       // a frame ends only on an accepted sample
                assert (nacc_q[7:0] == 8'hFF);             // first frame: exactly 256 accepted samples
                assert (frame_energy == ref_energy);       // energy belongs to the marked frame
            end
            if (past_valid2) begin
                assert (!(speech_start && p_start));       // single-cycle pulses
                assert (!(speech_end && p_end));
            end
        end
    end
endmodule
`default_nettype wire
