// Open VAD RTL — Phase 7 advanced PCM VAD candidate (smoothed-ZCR + energy-modulation gate).
// Portable synthesizable RTL; no vendor-specific primitives; no floating point.
// The original Phase 3 baseline remains in rtl/pcm_vad.sv for comparison.
`timescale 1ns/1ps
`default_nettype none
/* verilator lint_off DECLFILENAME */

// ---------------------------------------------------------------------------
// Energy feature: frame mean-square energy (same fixed-point contract as Phase 3)
// ---------------------------------------------------------------------------
module pcm_vad_adv_energy #(
    parameter int unsigned FRAME_LEN = 256,
    parameter int unsigned SAMPLE_W  = 16
) (
    input  logic                      clk,
    input  logic                      rst_n,
    input  logic                      sample_valid,
    input  logic signed [SAMPLE_W-1:0] pcm_sample,
    output logic                      frame_complete,
    output logic [2*SAMPLE_W-2:0]     energy_next,
    output logic                      frame_valid,
    output logic [2*SAMPLE_W-2:0]     frame_energy
);
    localparam int unsigned SHIFT    = $clog2(FRAME_LEN);
    localparam int unsigned SQ_W     = 2 * SAMPLE_W - 1;
    localparam int unsigned ACC_W    = SQ_W + SHIFT;
    localparam int unsigned IDX_W    = SHIFT;

    localparam logic [IDX_W-1:0] LAST_IDX = IDX_W'(FRAME_LEN - 1);

    /* verilator lint_off UNUSEDSIGNAL */
    logic signed [2*SAMPLE_W-1:0] square_full;
    /* verilator lint_on UNUSEDSIGNAL */
    logic [SQ_W-1:0]   square;
    logic [ACC_W-1:0]  acc;
    logic [IDX_W-1:0]  idx;
    logic [ACC_W-1:0]  sum_next;

    assign square_full   = pcm_sample * pcm_sample;
    assign square        = square_full[2*SAMPLE_W-2:0];
    assign sum_next      = acc + {{(ACC_W - SQ_W){1'b0}}, square};
    assign energy_next   = sum_next[ACC_W-1:SHIFT];
    assign frame_complete = sample_valid && (idx == LAST_IDX);

    always_ff @(posedge clk) begin
        if (!rst_n) begin
            acc          <= '0;
            idx          <= '0;
            frame_valid  <= 1'b0;
            frame_energy <= '0;
        end else begin
            frame_valid <= 1'b0;
            if (sample_valid) begin
                if (idx == LAST_IDX) begin
                    acc          <= '0;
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
endmodule

// ---------------------------------------------------------------------------
// Zero-crossing-rate feature: sign-bit transitions over the accepted frame samples
// ---------------------------------------------------------------------------
module pcm_vad_adv_zcr #(
    parameter int unsigned SAMPLE_W = 16
) (
    input  logic                      clk,
    input  logic                      rst_n,
    input  logic                      sample_valid,
    input  logic signed [SAMPLE_W-1:0] pcm_sample,
    input  logic                      frame_complete,
    output logic [7:0]                zcr_next,
    output logic [7:0]                frame_zcr
);
    logic       have_prev;
    logic       prev_sign;
    logic [7:0] count;
    logic       cur_sign;
    logic [7:0] count_after;

    assign cur_sign = pcm_sample[SAMPLE_W-1];
    assign count_after = !have_prev ? 8'd0 : (count + (cur_sign != prev_sign ? 8'd1 : 8'd0));
    assign zcr_next = count_after;

    always_ff @(posedge clk) begin
        if (!rst_n) begin
            have_prev <= 1'b0;
            prev_sign <= 1'b0;
            count     <= 8'd0;
            frame_zcr <= 8'd0;
        end else if (sample_valid) begin
            if (frame_complete) begin
                frame_zcr <= count_after;
                count     <= 8'd0;
                have_prev <= 1'b0;
                prev_sign <= 1'b0;
            end else begin
                count     <= count_after;
                have_prev <= 1'b1;
                prev_sign <= cur_sign;
            end
        end
    end
endmodule

// ---------------------------------------------------------------------------
// Gate feature: exponential moving averages of ZCR and energy + steady/music_like
// Fixed-point: zema_q8 = Q8 of ZCR (16 bits, max 255*256=65280);
//              eema_q8 = Q8 of energy (39 bits, max (2^31-1)*256);
//              EMA update x += (target - x) >> EMA_SHIFT (arithmetic shift).
// ---------------------------------------------------------------------------
module pcm_vad_adv_gate #(
    parameter int unsigned ENERGY_W   = 31,
    parameter int unsigned ZCR_MAX    = 122,
    parameter int unsigned EMA_SHIFT  = 6,
    parameter int unsigned MOD_SHIFT  = 3
) (
    input  logic                clk,
    input  logic                rst_n,
    input  logic                frame_complete,
    input  logic [ENERGY_W-1:0] energy_next,
    input  logic [7:0]          zcr_next,
    output logic                music_like
);
    localparam int unsigned EEMA_W = ENERGY_W + 8;  // 39 bits
    localparam int unsigned ZEMA_W = 16;            // 8 + 8
    localparam logic [ZEMA_W-1:0] ZCR_THRESH = ZEMA_W'(ZCR_MAX << 8);

    logic [ZEMA_W-1:0] zema_q8;
    logic [EEMA_W-1:0] eema_q8;
    logic              first_frame;

    logic [ZEMA_W-1:0] zema_target;
    logic [EEMA_W-1:0] eema_target;
    logic [ZEMA_W-1:0] zema_next;
    logic [EEMA_W-1:0] eema_next;
    logic signed [ZEMA_W:0]   z_diff;
    logic signed [EEMA_W:0]   e_diff;
    /* verilator lint_off UNUSEDSIGNAL */
    logic signed [ZEMA_W:0]   z_sum;
    logic signed [EEMA_W:0]   e_sum;
    /* verilator lint_on UNUSEDSIGNAL */
    logic [ENERGY_W-1:0]      eema_int;
    logic [ENERGY_W-1:0]      e_abs_diff;
    logic                     steady;

    assign zema_target = {zcr_next, 8'b0};
    assign eema_target = {energy_next, 8'b0};

    // Signed differences and arithmetic shifts (EMA_SHIFT >= 1 checked at elaboration)
    assign z_diff = $signed({1'b0, zema_target}) - $signed({1'b0, zema_q8});
    assign e_diff = $signed({1'b0, eema_target}) - $signed({1'b0, eema_q8});
    assign z_sum = $signed({1'b0, zema_q8}) + (z_diff >>> EMA_SHIFT);
    assign e_sum = $signed({1'b0, eema_q8}) + (e_diff >>> EMA_SHIFT);

    assign zema_next = first_frame ? zema_target : z_sum[ZEMA_W-1:0];
    assign eema_next = first_frame ? eema_target : e_sum[EEMA_W-1:0];

    assign eema_int = eema_next[EEMA_W-1:8];
    assign e_abs_diff = (energy_next >= eema_int) ? (energy_next - eema_int) : (eema_int - energy_next);
    assign steady = (e_abs_diff <= (eema_int >> MOD_SHIFT));
    assign music_like = (zema_next > ZCR_THRESH) && steady;

    always_ff @(posedge clk) begin
        if (!rst_n) begin
            zema_q8    <= '0;
            eema_q8    <= '0;
            first_frame <= 1'b1;
        end else if (frame_complete) begin
            zema_q8     <= zema_next;
            eema_q8     <= eema_next;
            first_frame <= 1'b0;
        end
    end
endmodule

// ---------------------------------------------------------------------------
// Hysteresis / confirmation state machine (same semantics as Phase 3 plus music_like)
// ---------------------------------------------------------------------------
module pcm_vad_adv_fsm #(
    parameter int unsigned ENERGY_W      = 31,
    parameter int unsigned ONSET_THRESH  = 1_000_000,
    parameter int unsigned OFFSET_THRESH = 250_000,
    parameter int unsigned ONSET_FRAMES  = 3,
    parameter int unsigned OFFSET_FRAMES = 5
) (
    input  logic                clk,
    input  logic                rst_n,
    input  logic                frame_complete,
    input  logic [ENERGY_W-1:0] energy_next,
    input  logic                music_like,
    output logic                speech_active,
    output logic                speech_start,
    output logic                speech_end
);
    localparam int unsigned ON_CNT_W  = $clog2(ONSET_FRAMES + 1);
    localparam int unsigned OFF_CNT_W = $clog2(OFFSET_FRAMES + 1);
    localparam logic [ON_CNT_W-1:0]  ON_LAST  = ON_CNT_W'(ONSET_FRAMES - 1);
    localparam logic [OFF_CNT_W-1:0] OFF_LAST = OFF_CNT_W'(OFFSET_FRAMES - 1);
    localparam logic [ENERGY_W-1:0]  ONSET_T  = ONSET_THRESH[ENERGY_W-1:0];
    localparam logic [ENERGY_W-1:0]  OFFSET_T = OFFSET_THRESH[ENERGY_W-1:0];

    localparam logic LISTENING = 1'b0;
    localparam logic SPEECH    = 1'b1;

    logic                state;
    logic [ON_CNT_W-1:0] onset_cnt;
    logic [OFF_CNT_W-1:0] quiet_cnt;

    /* verilator lint_off UNSIGNED */
    wire onset_hit  = (energy_next >= ONSET_T) && !music_like;
    wire offset_hit = (energy_next < OFFSET_T) || music_like;
    /* verilator lint_on UNSIGNED */

    assign speech_active = (state == SPEECH);

    always_ff @(posedge clk) begin
        if (!rst_n) begin
            state        <= LISTENING;
            onset_cnt    <= '0;
            quiet_cnt    <= '0;
            speech_start <= 1'b0;
            speech_end   <= 1'b0;
        end else begin
            speech_start <= 1'b0;
            speech_end   <= 1'b0;
            if (frame_complete) begin
                if (state == LISTENING) begin
                    if (onset_hit) begin
                        if (onset_cnt == ON_LAST) begin
                            onset_cnt    <= '0;
                            quiet_cnt    <= '0;
                            speech_start <= 1'b1;
                            state        <= SPEECH;
                        end else begin
                            onset_cnt <= onset_cnt + 1'b1;
                        end
                    end else begin
                        onset_cnt <= '0;
                    end
                end else begin
                    if (offset_hit) begin
                        if (quiet_cnt == OFF_LAST) begin
                            onset_cnt  <= '0;
                            quiet_cnt  <= '0;
                            speech_end <= 1'b1;
                            state      <= LISTENING;
                        end else begin
                            quiet_cnt <= quiet_cnt + 1'b1;
                        end
                    end else begin
                        quiet_cnt <= '0;
                    end
                end
            end
        end
    end
endmodule

// ---------------------------------------------------------------------------
// Top: advanced PCM VAD candidate
// ---------------------------------------------------------------------------
module pcm_vad_adv #(
    parameter int unsigned FRAME_LEN     = 256,
    parameter int unsigned SAMPLE_W      = 16,
    parameter int unsigned ONSET_THRESH  = 1_000_000,
    parameter int unsigned OFFSET_THRESH = 250_000,
    parameter int unsigned ONSET_FRAMES  = 3,
    parameter int unsigned OFFSET_FRAMES = 5,
    parameter int unsigned ZCR_MAX       = 122,
    parameter int unsigned EMA_SHIFT     = 6,
    parameter int unsigned MOD_SHIFT     = 3
) (
    input  logic                      clk,
    input  logic                      rst_n,
    input  logic                      sample_valid,
    input  logic signed [SAMPLE_W-1:0] pcm_sample,
    output logic                      frame_valid,
    output logic [2*SAMPLE_W-2:0]     frame_energy,
    output logic [7:0]                frame_zcr,
    output logic                      speech_active,
    output logic                      speech_start,
    output logic                      speech_end
);
    localparam int unsigned ENERGY_W = 2 * SAMPLE_W - 1;
    localparam int unsigned ENERGY_MAX = (1 << ENERGY_W) - 1;

    localparam bit FRAME_LEN_OK = (FRAME_LEN >= 2) && ((FRAME_LEN & (FRAME_LEN - 1)) == 0);
    localparam bit SAMPLE_W_OK  = (SAMPLE_W == 16);
    localparam bit ONSET_OK     = (ONSET_THRESH <= ENERGY_MAX);
    localparam bit OFFSET_OK    = (OFFSET_THRESH <= ONSET_THRESH);
    localparam bit ON_CNT_OK    = (ONSET_FRAMES >= 1);
    localparam bit OFF_CNT_OK   = (OFFSET_FRAMES >= 1);
    localparam bit ZCR_OK       = (ZCR_MAX <= 255);
    localparam bit EMA_OK       = (EMA_SHIFT >= 1) && (EMA_SHIFT <= 16);
    localparam bit MOD_OK       = (MOD_SHIFT <= 30);
    localparam bit PARAMS_OK    = FRAME_LEN_OK && SAMPLE_W_OK && ONSET_OK && OFFSET_OK &&
                                  ON_CNT_OK && OFF_CNT_OK && ZCR_OK && EMA_OK && MOD_OK;

`ifndef SYNTHESIS
    initial begin
        if (!FRAME_LEN_OK) begin $display("CHECKFAIL_FRAME_LEN"); $fatal(1, " "); end
        else if (!SAMPLE_W_OK) begin $display("CHECKFAIL_SAMPLE_W"); $fatal(1, " "); end
        else if (!ONSET_OK) begin $display("CHECKFAIL_ONSET_THRESH"); $fatal(1, " "); end
        else if (!OFFSET_OK) begin $display("CHECKFAIL_HYSTERESIS"); $fatal(1, " "); end
        else if (!ON_CNT_OK) begin $display("CHECKFAIL_ONSET_FRAMES"); $fatal(1, " "); end
        else if (!OFF_CNT_OK) begin $display("CHECKFAIL_OFFSET_FRAMES"); $fatal(1, " "); end
        else if (!ZCR_OK) begin $display("CHECKFAIL_ZCR_MAX"); $fatal(1, " "); end
        else if (!EMA_OK) begin $display("CHECKFAIL_EMA_SHIFT"); $fatal(1, " "); end
        else if (!MOD_OK) begin $display("CHECKFAIL_MOD_SHIFT"); $fatal(1, " "); end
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
        end else if (!ZCR_OK) begin : g_err_zcr_max
            $error("CHECKFAIL_ZCR_MAX");
        end else if (!EMA_OK) begin : g_err_ema_shift
            $error("CHECKFAIL_EMA_SHIFT");
        end else if (!MOD_OK) begin : g_err_mod_shift
            $error("CHECKFAIL_MOD_SHIFT");
        end
    endgenerate

    logic                      frame_complete;
    logic [ENERGY_W-1:0]       energy_next;
    logic [7:0]                zcr_next;
    logic                      music_like;

    generate
        if (PARAMS_OK) begin : g_impl
            pcm_vad_adv_energy #(.FRAME_LEN(FRAME_LEN), .SAMPLE_W(SAMPLE_W)) u_energy (
                .clk(clk), .rst_n(rst_n), .sample_valid(sample_valid), .pcm_sample(pcm_sample),
                .frame_complete(frame_complete), .energy_next(energy_next),
                .frame_valid(frame_valid), .frame_energy(frame_energy));

            pcm_vad_adv_zcr #(.SAMPLE_W(SAMPLE_W)) u_zcr (
                .clk(clk), .rst_n(rst_n), .sample_valid(sample_valid), .pcm_sample(pcm_sample),
                .frame_complete(frame_complete), .zcr_next(zcr_next), .frame_zcr(frame_zcr));

            pcm_vad_adv_gate #(.ENERGY_W(ENERGY_W), .ZCR_MAX(ZCR_MAX),
                               .EMA_SHIFT(EMA_SHIFT), .MOD_SHIFT(MOD_SHIFT)) u_gate (
                .clk(clk), .rst_n(rst_n), .frame_complete(frame_complete),
                .energy_next(energy_next), .zcr_next(zcr_next), .music_like(music_like));

            pcm_vad_adv_fsm #(.ENERGY_W(ENERGY_W), .ONSET_THRESH(ONSET_THRESH),
                              .OFFSET_THRESH(OFFSET_THRESH), .ONSET_FRAMES(ONSET_FRAMES),
                              .OFFSET_FRAMES(OFFSET_FRAMES)) u_fsm (
                .clk(clk), .rst_n(rst_n), .frame_complete(frame_complete),
                .energy_next(energy_next), .music_like(music_like),
                .speech_active(speech_active), .speech_start(speech_start), .speech_end(speech_end));
        end else begin : g_invalid
            assign frame_valid   = 1'b0;
            assign frame_energy  = '0;
            assign frame_zcr     = 8'd0;
            assign speech_active = 1'b0;
            assign speech_start  = 1'b0;
            assign speech_end    = 1'b0;
        end
    endgenerate
endmodule

`default_nettype wire
/* verilator lint_on DECLFILENAME */
