// Negative control: same harness with a property that is FALSE (a silent frame has energy 0),
// used to show that the proof flow does detect violations.
`timescale 1ns/1ps
`default_nettype none
module vad_formal_bad (input logic clk);
    localparam int unsigned FL = 4;
    logic rst_n = 1'b0;
    logic sample_valid;
    logic signed [15:0] pcm_sample;
    wire frame_valid;
    wire [30:0] frame_energy;
    wire speech_active, speech_start, speech_end;

    pcm_vad #(
        .FRAME_LEN(FL), .ONSET_THRESH(1000000), .OFFSET_THRESH(250000),
        .ONSET_FRAMES(2), .OFFSET_FRAMES(2)
    ) u (
        .clk(clk), .rst_n(rst_n), .sample_valid(sample_valid), .pcm_sample(pcm_sample),
        .frame_valid(frame_valid), .frame_energy(frame_energy),
        .speech_active(speech_active), .speech_start(speech_start), .speech_end(speech_end)
    );

    initial rst_n = 1'b0;
    always @(posedge clk) rst_n <= 1'b1;

    always @(posedge clk) if (rst_n && frame_valid) assert (frame_energy > 0);
endmodule
`default_nettype wire
