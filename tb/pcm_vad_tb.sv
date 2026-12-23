// Standalone Icarus Verilog testbench (no cocotb): self-checking scripted sequence.
`timescale 1ns/1ps
`default_nettype none
module pcm_vad_tb;
    localparam int FL = 8;
    logic clk = 1'b0;
    logic rst_n = 1'b0;
    logic sample_valid = 1'b0;
    logic signed [15:0] pcm_sample = '0;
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

    always #5 clk = ~clk;

    int frames = 0, starts = 0, ends = 0, errors = 0;

    task automatic drive(input int unsigned amplitude);
        int unsigned i;
        begin
            for (i = 0; i < FL; i = i + 1) begin
                @(negedge clk);
                sample_valid = 1'b1;
                pcm_sample  = amplitude[15:0];
                @(posedge clk); #1;
                sample_valid = 1'b0;
                if (frame_valid) begin
                    frames = frames + 1;
                    $display("TB_FRAME %0d energy=%0d active=%0d start=%0d end=%0d",
                             frames, frame_energy, speech_active, speech_start, speech_end);
                    if (speech_start && speech_end) errors = errors + 1;
                    if (speech_start && !speech_active) errors = errors + 1;
                end
                if (speech_start) starts = starts + 1;
                if (speech_end) ends = ends + 1;
            end
        end
    endtask

    initial begin
        repeat (2) @(posedge clk);
        rst_n = 1'b1;
        drive(0);   drive(0);                      // 2 quiet frames
        drive(1000); drive(1000); drive(1000);     // 3 loud frames -> start on the 2nd
        drive(0);   drive(0);                      // 2 quiet frames -> end on the 2nd
        if (frames != 7 || starts != 1 || ends != 1 || errors != 0)
            $display("TB_RESULT=FAIL frames=%0d starts=%0d ends=%0d errors=%0d", frames, starts, ends, errors);
        else
            $display("TB_RESULT=PASS frames=%0d starts=%0d ends=%0d errors=%0d", frames, starts, ends, errors);
        $finish;
    end
endmodule
`default_nettype wire
