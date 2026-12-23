// Open VAD RTL - first PCM-domain VAD baseline (Phase 3).
// Vendor-independent, synthesizable, no FPGA/ASIC-specific primitives, no floating point.
// Phase 4.2: explicit legal parameter contract and portable elaboration/simulation checks (F1-F3, F8).
//
// Frame energy (fixed point, unsigned, unit = 1 LSB^2 of the 16-bit input):
//     E = (sum of x_i^2 over FRAME_LEN samples) >> SHIFT,  SHIFT = log2(FRAME_LEN)
// Widths (see docs/fixed-point.md):
//     SQ_W     = 2*SAMPLE_W - 1      = 31 bits (max |x| = 2^15 -> x^2 <= 2^30)
//     ENERGY_W = SQ_W                = 31 bits (max mean square = 2^30)
//     ACC_W    = SQ_W + SHIFT        = 39 bits (max sum = FRAME_LEN*2^30 = 2^38)
`timescale 1ns/1ps
`default_nettype none

module pcm_vad #(
    parameter int unsigned FRAME_LEN     = 256,          // samples per frame, power of two, >= 2
    parameter int unsigned SAMPLE_W      = 16,           // signed PCM sample width (fixed at 16)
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
    output logic [2*SAMPLE_W-2:0]     frame_energy,      // mean square of the completed frame
    output logic                      speech_active,     // level: detector is in speech state
    output logic                      speech_start,      // one-cycle pulse on onset confirmation
    output logic                      speech_end         // one-cycle pulse on offset confirmation
);
    localparam int unsigned SHIFT    = $clog2(FRAME_LEN);
    localparam int unsigned SQ_W     = 2 * SAMPLE_W - 1;
    localparam int unsigned ENERGY_W = SQ_W;
    localparam int unsigned ACC_W    = SQ_W + SHIFT;
    localparam int unsigned ON_CNT_W_RAW = $clog2(ONSET_FRAMES + 1);
    localparam int unsigned OFF_CNT_W_RAW = $clog2(OFFSET_FRAMES + 1);

    // Legal parameter domain (see docs/phase-4.2-parameter-hardening.md).
    localparam int unsigned ENERGY_MAX = (1 << ENERGY_W) - 1;   // 2^31 - 1
    localparam bit FRAME_LEN_OK = (FRAME_LEN >= 2) && ((FRAME_LEN & (FRAME_LEN - 1)) == 0);
    localparam bit SAMPLE_W_OK  = (SAMPLE_W == 16);
    localparam bit ONSET_OK     = (ONSET_THRESH <= ENERGY_MAX);
    localparam bit OFFSET_OK    = (OFFSET_THRESH <= ONSET_THRESH);
    localparam bit ON_CNT_OK    = (ONSET_FRAMES >= 1);
    localparam bit OFF_CNT_OK   = (OFFSET_FRAMES >= 1);
    localparam bit PARAMS_OK    = FRAME_LEN_OK && SAMPLE_W_OK && ONSET_OK &&
                                  OFFSET_OK && ON_CNT_OK && OFF_CNT_OK;

    // Clamp derived widths to >= 1 for illegal parameters so the diagnostic path
    // is reached cleanly (no unrelated zero/negative range errors).
    localparam int unsigned IDX_W     = (FRAME_LEN_OK && SHIFT >= 1) ? SHIFT : 1;
    localparam int unsigned ON_CNT_W  = (ON_CNT_OK && ON_CNT_W_RAW >= 1) ? ON_CNT_W_RAW : 1;
    localparam int unsigned OFF_CNT_W = (OFF_CNT_OK && OFF_CNT_W_RAW >= 1) ? OFF_CNT_W_RAW : 1;

    // Every invalid class has a unique constant token so negative tests confirm
    // rejection for the intended reason in Verilator, Icarus, and Yosys.
`ifndef SYNTHESIS
    initial begin
        if (!FRAME_LEN_OK) begin
            $display("CHECKFAIL_FRAME_LEN");
            $fatal(1, " ");
        end else if (!SAMPLE_W_OK) begin
            $display("CHECKFAIL_SAMPLE_W");
            $fatal(1, " ");
        end else if (!ONSET_OK) begin
            $display("CHECKFAIL_ONSET_THRESH");
            $fatal(1, " ");
        end else if (!OFFSET_OK) begin
            $display("CHECKFAIL_HYSTERESIS");
            $fatal(1, " ");
        end else if (!ON_CNT_OK) begin
            $display("CHECKFAIL_ONSET_FRAMES");
            $fatal(1, " ");
        end else if (!OFF_CNT_OK) begin
            $display("CHECKFAIL_OFFSET_FRAMES");
            $fatal(1, " ");
        end
    end
`endif

    generate
        if (!FRAME_LEN_OK) begin : g_err_frame_len
            $error("CHECKFAIL_FRAME_LEN");
        end else if (!SAMPLE_W_OK) begin : g_err_sample_w
            $error("CHECKFAIL_SAMPLE_W");
        end else if (!ONSET_OK) begin : g_err_onset_thresh
            $error("CHECKFAIL_ONSET_THRESH");
        end else if (!OFFSET_OK) begin : g_err_hysteresis
            $error("CHECKFAIL_HYSTERESIS");
        end else if (!ON_CNT_OK) begin : g_err_onset_frames
            $error("CHECKFAIL_ONSET_FRAMES");
        end else if (!OFF_CNT_OK) begin : g_err_offset_frames
            $error("CHECKFAIL_OFFSET_FRAMES");
        end
    endgenerate

    localparam logic [IDX_W-1:0]     LAST_IDX  = IDX_W'(FRAME_LEN - 1);
    localparam logic [ON_CNT_W-1:0]  ON_LAST   = ON_CNT_W'(ONSET_FRAMES - 1);
    localparam logic [OFF_CNT_W-1:0] OFF_LAST  = OFF_CNT_W'(OFFSET_FRAMES - 1);
    // Thresholds are range-checked against ENERGY_MAX before narrowing; no silent truncation.
    localparam logic [ENERGY_W-1:0]  ONSET_T   = ONSET_THRESH[ENERGY_W-1:0];
    localparam logic [ENERGY_W-1:0]  OFFSET_T  = OFFSET_THRESH[ENERGY_W-1:0];

    localparam logic LISTENING = 1'b0;
    localparam logic SPEECH    = 1'b1;

    // -----------------------------------------------------------------
    // Energy datapath
    // -----------------------------------------------------------------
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
    // Gate combinational arithmetic cleanly so invalid parameters never create an illegal range.
    assign energy_next    = PARAMS_OK ? sum_next[ACC_W-1:SHIFT] : '0;
    assign frame_complete = PARAMS_OK && sample_valid && (idx == LAST_IDX);

    always_ff @(posedge clk) begin
        if (!rst_n) begin
            acc          <= '0;
            idx          <= '0;
            frame_valid  <= 1'b0;
            frame_energy <= '0;
        end else begin
            frame_valid <= 1'b0;                           // one-cycle pulse
            if (PARAMS_OK && sample_valid) begin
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

    // -----------------------------------------------------------------
    // Detector state machine (evaluates the frame at the same clock edge that
    // publishes frame_valid, so events, frame_valid and frame_energy align)
    // -----------------------------------------------------------------
    logic                state;
    logic [ON_CNT_W-1:0]  onset_cnt;   // consecutive frames with E >= ONSET_THRESH
    logic [OFF_CNT_W-1:0] quiet_cnt;   // consecutive frames with E <  OFFSET_THRESH

    assign speech_active = (state == SPEECH);

    // With legal threshold 0 (or 2^31-1), Verilator -Wall flags the constant unsigned
    // comparison. The parameter is legal and the comparison result is well defined;
    // waive only these two comparisons, not the parameter checks.
    /* verilator lint_off UNSIGNED */
    wire onset_hit  = (energy_next >= ONSET_T);
    wire offset_hit = (energy_next <  OFFSET_T);
    /* verilator lint_on UNSIGNED */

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
            if (PARAMS_OK && frame_complete) begin
                if (state == LISTENING) begin
                    if (onset_hit) begin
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
                    if (offset_hit) begin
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

`default_nettype wire
