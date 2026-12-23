// Phase 10A mapping wrapper for the Phase 3 PCM VAD baseline.
// No functional change: pure port wrapper around rtl/pcm_vad.sv with default parameters.
`timescale 1ns/1ps
`default_nettype none
module pcm_vad_top (
    input  logic                      clk,
    input  logic                      rst_n,
    input  logic                      sample_valid,
    input  logic signed [15:0]        pcm_sample,
    output logic                      frame_valid,
    output logic [30:0]               frame_energy,
    output logic                      speech_active,
    output logic                      speech_start,
    output logic                      speech_end
);
    pcm_vad u_vad (
        .clk(clk), .rst_n(rst_n), .sample_valid(sample_valid), .pcm_sample(pcm_sample),
        .frame_valid(frame_valid), .frame_energy(frame_energy),
        .speech_active(speech_active), .speech_start(speech_start), .speech_end(speech_end)
    );
endmodule
`default_nettype wire
