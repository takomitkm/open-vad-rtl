// Open VAD RTL - first PCM-domain VAD baseline (Phase 3).
// Vendor-independent, synthesizable, no FPGA/ASIC-specific primitives, no floating point.
//
// Frame energy (fixed point, unsigned, unit = 1 LSB^2 of the 16-bit input):
//     E = (sum of x_i^2 over FRAME_LEN samples) >> SHIFT,  SHIFT = log2(FRAME_LEN)
// Widths (see docs/fixed-point.md):
//     SQ_W     = 2*SAMPLE_W - 1      = 31 bits (max |x| = 2^15 -> x^2 <= 2^30)
//     ACC_W    = SQ_W + SHIFT        = 39 bits (max sum = FRAME_LEN*2^30 = 2^38)
//     ENERGY_W = ACC_W - SHIFT       = 31 bits (max mean square = 2^30)
`timescale 1ns/1ps
`default_nettype none

module pcm_vad_baseline #(
    parameter int unsigned FRAME_LEN     = 256,          // samples per frame, power of two
    parameter int unsigned SAMPLE_W      = 16,           // signed PCM sample width
    parameter int unsigned ENERGY_W      = 2 * SAMPLE_W - 1,
    parameter int unsigned ONSET_THRESH  = 1_000_000,    // energy units (>= triggers onset)
    parameter int unsigned OFFSET_THRESH = 250_000,      // energy units (<  triggers offset)
    parameter int unsigned ONSET_FRAMES  = 3,            // consecutive active frames to start
    parameter int unsigned OFFSET_FRAMES = 5             // consecutive quiet frames to stop
) (
    input  logic                      clk,
    input  logic                      rst_n,             // synchronous, active low
    input  logic                      sample_valid,      // accept pcm_sample on this cycle
    input  logic signed [SAMPLE_W-1:0] pcm_sample,
    output logic                      frame_valid,       // one-cycle pulse: a frame completed
    output logic [ENERGY_W-1:0]        frame_energy,      // mean square of the completed frame
    output logic                      speech_active,     // level: detector is in speech state
    output logic                      speech_start,      // one-cycle pulse on onset confirmation
    output logic                      speech_end         // one-cycle pulse on offset confirmation
);
    localparam int unsigned SHIFT    = $clog2(FRAME_LEN);
    localparam int unsigned SQ_W     = 2 * SAMPLE_W - 1;
    localparam int unsigned ACC_W    = SQ_W + SHIFT;
    localparam int unsigned IDX_W    = $clog2(FRAME_LEN);
    localparam int unsigned ON_CNT_W = $clog2(ONSET_FRAMES + 1);
    localparam int unsigned OFF_CNT_W = $clog2(OFFSET_FRAMES + 1);

    localparam logic [IDX_W-1:0]     LAST_IDX  = IDX_W'(FRAME_LEN - 1);
    localparam logic [ON_CNT_W-1:0]  ON_LAST   = ON_CNT_W'(ONSET_FRAMES - 1);
    localparam logic [OFF_CNT_W-1:0] OFF_LAST  = OFF_CNT_W'(OFFSET_FRAMES - 1);
    // Thresholds cut to the energy width so comparisons are width-clean (no implicit widening).
    localparam logic [ENERGY_W-1:0]  ONSET_T   = ONSET_THRESH[ENERGY_W-1:0];
    localparam logic [ENERGY_W-1:0]  OFFSET_T  = OFFSET_THRESH[ENERGY_W-1:0];

    localparam logic LISTENING = 1'b0;
    localparam logic SPEECH    = 1'b1;

    // ---------------------------------------------------------------------
    // Energy datapath
    // ---------------------------------------------------------------------
    /* verilator lint_off UNUSEDSIGNAL */
    // 32-bit product of two signed 16-bit values; bit 31 is the sign bit and is always 0
    // because |x| <= 2^15 implies x^2 <= 2^30. Only bits [30:0] carry information.
    logic signed [2*SAMPLE_W-1:0] square_full;
    /* verilator lint_on UNUSEDSIGNAL */
    logic [SQ_W-1:0]              square;
    logic [ACC_W-1:0]             acc;        // squares of the samples already in the frame
    logic [IDX_W-1:0]             idx;        // number of samples already in the frame
    logic [ACC_W-1:0]             sum_next;
    logic [ENERGY_W-1:0]          energy_next;
    logic                         frame_complete;

    assign square_full = pcm_sample * pcm_sample;          // exact: |x| <= 2^15, x^2 <= 2^30
    assign square      = square_full[2*SAMPLE_W-2:0];      // bit 31 of the product is always 0

    assign sum_next       = acc + {{(ACC_W - SQ_W){1'b0}}, square};   // <= 2^38, fits ACC_W exactly
    assign energy_next    = sum_next[ACC_W-1:SHIFT];       // truncation (no rounding term)
    assign frame_complete = sample_valid && (idx == LAST_IDX);

    always_ff @(posedge clk) begin
        if (!rst_n) begin
            acc          <= '0;
            idx          <= '0;
            frame_valid  <= 1'b0;
            frame_energy <= '0;
        end else begin
            frame_valid <= 1'b0;                           // one-cycle pulse
            if (sample_valid) begin
                if (idx == LAST_IDX) begin                 // last sample of the frame
                    acc          <= '0;                    // next frame starts empty
                    idx          <= '0;
                    frame_energy <= energy_next;
                    frame_valid  <= 1'b1;
                end else begin
                    acc <= sum_next;
                    idx <= idx + 1'b1;
                end
            end
        end
    end

    // ---------------------------------------------------------------------
    // Detector state machine (evaluates the frame at the same clock edge that
    // publishes frame_valid, so events, frame_valid and frame_energy align)
    // ---------------------------------------------------------------------
    logic                state;
    logic [ON_CNT_W-1:0]  onset_cnt;   // consecutive frames with E >= ONSET_THRESH
    logic [OFF_CNT_W-1:0] quiet_cnt;   // consecutive frames with E <  OFFSET_THRESH

    assign speech_active = (state == SPEECH);

    always_ff @(posedge clk) begin
        if (!rst_n) begin
            state        <= LISTENING;
            onset_cnt    <= '0;
            quiet_cnt    <= '0;
            speech_start <= 1'b0;
            speech_end   <= 1'b0;
        end else begin
            speech_start <= 1'b0;                          // one-cycle pulses
            speech_end   <= 1'b0;
            if (frame_complete) begin
                if (state == LISTENING) begin
                    if (energy_next >= ONSET_T) begin
                        if (onset_cnt == ON_LAST) begin     // ONSET_FRAMES-th active frame
                            onset_cnt    <= '0;
                            quiet_cnt    <= '0;
                            speech_start <= 1'b1;
                            state        <= SPEECH;
                        end else begin
                            onset_cnt <= onset_cnt + 1'b1;  // saturates at ON_LAST
                        end
                    end else begin
                        onset_cnt <= '0;
                    end
                end else begin                             // SPEECH
                    if (energy_next < OFFSET_T) begin
                        if (quiet_cnt == OFF_LAST) begin     // OFFSET_FRAMES-th quiet frame
                            onset_cnt  <= '0;
                            quiet_cnt  <= '0;
                            speech_end <= 1'b1;
                            state      <= LISTENING;
                        end else begin
                            quiet_cnt <= quiet_cnt + 1'b1;   // saturates at OFF_LAST
                        end
                    end else begin
                        quiet_cnt <= '0;
                    end
                end
            end
        end
    end
endmodule


