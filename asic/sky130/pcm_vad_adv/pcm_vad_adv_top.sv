// Phase 10B mapping wrapper for the Phase 7 advanced PCM VAD candidate.
// No functional change: pure port wrapper around rtl/pcm_vad_adv.sv with frozen Phase 6 parameters.
`timescale 1ns/1ps
`default_nettype none
module pcm_vad_adv_top (
    input  logic                      clk,
    input  logic                      rst_n,
    input  logic                      sample_valid,
    input  logic signed [15:0]        pcm_sample,
    output logic                      frame_valid,
    output logic [30:0]               frame_energy,
    output logic [7:0]                frame_zcr,
    output logic                      speech_active,
    output logic                      speech_start,
    output logic                      speech_end
);
    pcm_vad_adv #(
        .FRAME_LEN(256), .SAMPLE_W(16),
        .ONSET_THRESH(1_000_000), .OFFSET_THRESH(250_000),
        .ONSET_FRAMES(3), .OFFSET_FRAMES(5),
        .ZCR_MAX(122), .EMA_SHIFT(6), .MOD_SHIFT(3)
    ) u_vad (
        .clk(clk), .rst_n(rst_n), .sample_valid(sample_valid), .pcm_sample(pcm_sample),
        .frame_valid(frame_valid), .frame_energy(frame_energy), .frame_zcr(frame_zcr),
        .speech_active(speech_active), .speech_start(speech_start), .speech_end(speech_end)
    );
endmodule
`default_nettype wire
