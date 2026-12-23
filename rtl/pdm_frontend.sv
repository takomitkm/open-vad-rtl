// Open VAD RTL — Phase 8 PDM microphone frontend (CIC decimator, first implementation).
// Portable synthesizable RTL; no vendor-specific primitives; no floating point.
//
// Interface contract (first implementation):
//   - pdm_clk is an EXTERNAL input clock owned by the host/microphone interface.
//   - pdm_data is sampled on the rising edge of pdm_clk (setup/hold per microphone datasheet).
//   - The frontend and the downstream PCM VAD may share the pdm_clk domain (single clock
//     domain, no CDC inside this block). If the VAD runs on another clock, synchronize
//     pcm_valid/pcm_sample outside this block.
//   - pcm_valid is a one-pdm_clk-cycle pulse every DECIM_RATIO pdm_clk cycles after the
//     startup settling interval; pcm_sample is signed 16-bit two's complement.
//   - Synchronous active-low reset (rst_n).
`timescale 1ns/1ps
`default_nettype none

module pdm_frontend #(
    parameter int unsigned DECIM_RATIO = 128,   // PDM clock / PCM sample rate (power of two)
    parameter int unsigned CIC_ORDER   = 3,     // number of integrator/comb stages
    parameter int unsigned PCM_W       = 16     // output signed PCM width (fixed at 16)
) (
    input  logic                  pdm_clk,
    input  logic                  rst_n,
    input  logic                  pdm_data,
    output logic                  pcm_valid,
    output logic signed [PCM_W-1:0] pcm_sample
);
    localparam int unsigned RLOG2 = $clog2(DECIM_RATIO);
    localparam int unsigned CIC_W = 2 + CIC_ORDER * RLOG2;   // signed width, +R^N and -R^N fit
    localparam int unsigned SHIFT = CIC_ORDER * RLOG2 - (PCM_W - 1);
    localparam bit RATIO_OK = (DECIM_RATIO >= 32) && ((DECIM_RATIO & (DECIM_RATIO - 1)) == 0);
    localparam bit ORDER_OK = (CIC_ORDER >= 1) && (CIC_ORDER <= 4);
    localparam bit PCM_OK = (PCM_W == 16);
    localparam bit SHIFT_OK = (SHIFT >= 0);

`ifndef SYNTHESIS
    initial begin
        if (!RATIO_OK) begin $display("CHECKFAIL_PDM_DECIM_RATIO"); $fatal(1, " "); end
        else if (!ORDER_OK) begin $display("CHECKFAIL_PDM_CIC_ORDER"); $fatal(1, " "); end
        else if (!PCM_OK) begin $display("CHECKFAIL_PDM_PCM_W"); $fatal(1, " "); end
        else if (!SHIFT_OK) begin $display("CHECKFAIL_PDM_SHIFT"); $fatal(1, " "); end
    end
`endif
    generate
        if (!RATIO_OK) begin : g_err_ratio
            $error("CHECKFAIL_PDM_DECIM_RATIO");
        end else if (!ORDER_OK) begin : g_err_order
            $error("CHECKFAIL_PDM_CIC_ORDER");
        end else if (!PCM_OK) begin : g_err_pcm
            $error("CHECKFAIL_PDM_PCM_W");
        end else if (!SHIFT_OK) begin : g_err_shift
            $error("CHECKFAIL_PDM_SHIFT");
        end
    endgenerate

    // Integrators (high rate) and comb delay registers (low rate, M=1)
    logic signed [CIC_W-1:0] integ      [0:CIC_ORDER-1];
    logic signed [CIC_W-1:0] int_next   [0:CIC_ORDER-1];
    logic signed [CIC_W-1:0] comb_delay [0:CIC_ORDER-1];
    logic signed [CIC_W-1:0] comb_in    [0:CIC_ORDER-1];
    logic signed [CIC_W-1:0] comb_out   [0:CIC_ORDER-1];
    logic signed [1:0]       in_s;
    logic [RLOG2-1:0]        cnt;
    logic [3:0]              out_count;
    logic signed [CIC_W-1:0] final_val;
    logic signed [CIC_W-1:0] scaled;
    logic signed [PCM_W-1:0] sat_val;
    logic                    decimate;

    assign in_s = pdm_data ? 2'sd1 : -2'sd1;

    // Integrator combinational chain
    integer ii;
    always @(*) begin
        int_next[0] = integ[0] + {{(CIC_W-2){in_s[1]}}, in_s};
        for (ii = 1; ii < CIC_ORDER; ii = ii + 1) begin
            int_next[ii] = integ[ii] + int_next[ii-1];
        end
    end

    assign decimate = (cnt == RLOG2'(DECIM_RATIO - 1));

    // Comb chain at decimation instants (uses the new integrator output)
    integer ci;
    always @(*) begin
        comb_in[0] = int_next[CIC_ORDER-1];
        for (ci = 0; ci < CIC_ORDER; ci = ci + 1) begin
            comb_out[ci] = comb_in[ci] - comb_delay[ci];
            if (ci < CIC_ORDER - 1) begin
                comb_in[ci+1] = comb_out[ci];
            end
        end
    end

    assign final_val = comb_out[CIC_ORDER-1];
    assign scaled    = final_val >>> SHIFT;

    // Saturate to signed PCM_W
    always @(*) begin
        if (scaled > $signed({{(CIC_W-PCM_W){1'b0}}, 1'b0, {(PCM_W-1){1'b1}}})) begin
            sat_val = {1'b0, {(PCM_W-1){1'b1}}};
        end else if (scaled < $signed({{(CIC_W-PCM_W+1){1'b1}}, {(PCM_W-1){1'b0}}})) begin
            sat_val = {1'b1, {(PCM_W-1){1'b0}}};
        end else begin
            sat_val = scaled[PCM_W-1:0];
        end
    end

    integer k;
    always_ff @(posedge pdm_clk) begin
        if (!rst_n) begin
            for (k = 0; k < CIC_ORDER; k = k + 1) begin
                integ[k]      <= '0;
                comb_delay[k] <= '0;
            end
            cnt        <= '0;
            out_count  <= 4'd0;
            pcm_valid  <= 1'b0;
            pcm_sample <= '0;
        end else begin
            pcm_valid <= 1'b0;
            for (k = 0; k < CIC_ORDER; k = k + 1) begin
                integ[k] <= int_next[k];
            end
            if (decimate) begin
                cnt <= '0;
                for (k = 0; k < CIC_ORDER; k = k + 1) begin
                    comb_delay[k] <= comb_in[k];
                end
                if (out_count >= 4'(CIC_ORDER)) begin
                    pcm_valid  <= 1'b1;
                    pcm_sample <= sat_val;
                end
                if (out_count < 4'd15) begin
                    out_count <= out_count + 4'd1;
                end
            end else begin
                cnt <= cnt + 1'b1;
            end
        end
    end
endmodule

`default_nettype wire
