// Directed edge-case testbench (Phase 3.1 adversarial review). Independent of cocotb.
// Checks: minimum/maximum signed samples, first/last sample inclusion, back-to-back frame
// energy attribution, invalid-sample gating, reset mid-frame.
`timescale 1ns/1ps
`default_nettype none
module pcm_vad_edge_tb;
    localparam int FL = 256;
    logic clk = 1'b0;
    logic rst_n = 1'b0;
    logic sample_valid = 1'b0;
    logic signed [15:0] pcm_sample = '0;
    wire frame_valid;
    wire [30:0] frame_energy;
    wire speech_active, speech_start, speech_end;

    pcm_vad #(.FRAME_LEN(FL), .ONSET_THRESH(1000000), .OFFSET_THRESH(250000),
              .ONSET_FRAMES(3), .OFFSET_FRAMES(5)) u (
        .clk(clk), .rst_n(rst_n), .sample_valid(sample_valid), .pcm_sample(pcm_sample),
        .frame_valid(frame_valid), .frame_energy(frame_energy),
        .speech_active(speech_active), .speech_start(speech_start), .speech_end(speech_end)
    );

    always #5 clk = ~clk;

    int errors = 0, frames = 0, starts = 0, ends = 0, k;
    int e_seq [32];

    task automatic cyc(input logic [15:0] sample, input bit valid);
        begin
            @(negedge clk);
            sample_valid = valid;
            pcm_sample  = sample;
            @(posedge clk); #1;
            if (frame_valid) begin
                e_seq[frames] = frame_energy;
                frames = frames + 1;
                $display("EDGE_FRAME %0d energy=%0d active=%0d start=%0d end=%0d",
                         frames, frame_energy, speech_active, speech_start, speech_end);
            end
            if (speech_start) starts = starts + 1;
            if (speech_end)   ends   = ends   + 1;
        end
    endtask

    task automatic drive_frame(input logic [15:0] sample, input bit valid);
        int n;
        begin
            for (n = 0; n < FL; n = n + 1) cyc(sample, valid);
        end
    endtask

    task automatic do_reset();
        int n;
        begin
            rst_n = 1'b0; sample_valid = 1'b0;
            for (n = 0; n < 2; n = n + 1) @(posedge clk);
            rst_n = 1'b1; @(posedge clk); #1;
        end
    endtask

    task automatic expect_frame(input int index, input longint exp, input string tag);
        begin
            if (index >= frames) begin
                errors = errors + 1; $display("EDGE_FAIL %s: frame %0d never completed", tag, index + 1);
            end else if (e_seq[index] !== exp) begin
                errors = errors + 1; $display("EDGE_FAIL %s: frame %0d energy=%0d expected=%0d",
                                             tag, index + 1, e_seq[index], exp);
            end else begin
                $display("EDGE_OK   %s: frame %0d energy=%0d", tag, index + 1, e_seq[index]);
            end
        end
    endtask

    initial begin
        repeat (2) @(posedge clk);
        rst_n = 1'b1;

        do_reset(); drive_frame(16'h8000, 1'b1);          // all samples = -32768
        expect_frame(0, 1073741824, "T1 min sample -32768");

        do_reset(); drive_frame(16'h7FFF, 1'b1);          // all samples = +32767
        expect_frame(1, 1073676289, "T2 max sample +32767");

        do_reset(); cyc(16'h8000, 1'b1); drive_frame(16'h0000, 1'b1);
        expect_frame(2, 4194304, "T3 first sample included");

        do_reset(); for (k = 0; k < FL - 1; k = k + 1) cyc(16'h0000, 1'b1); cyc(16'h8000, 1'b1);
        expect_frame(3, 4194304, "T4 last sample included");

        do_reset(); drive_frame(16'h03E8, 1'b1); drive_frame(16'h0000, 1'b1); drive_frame(16'h07D0, 1'b1);
        expect_frame(4, 1000000, "T5 back-to-back frame 1 (1000)");
        expect_frame(5, 0,       "T5 back-to-back frame 2 (0)");
        expect_frame(6, 4000000, "T5 back-to-back frame 3 (2000)");

        do_reset(); for (k = 0; k < FL - 1; k = k + 1) cyc(16'h03E8, 1'b1);
        for (k = 0; k < 10; k = k + 1) cyc(16'h0000, 1'b0); cyc(16'h03E8, 1'b1);
        expect_frame(7, 1000000, "T6 invalid samples do not advance");

        do_reset(); for (k = 0; k < FL / 2; k = k + 1) cyc(16'h03E8, 1'b1);
        do_reset(); drive_frame(16'h0000, 1'b1);
        expect_frame(8, 0, "T7 reset mid-frame discards partial frame");

        if (errors == 0 && frames == 9 && starts == 0 && ends == 0)
            $display("EDGE_RESULT=PASS frames=%0d errors=%0d starts=%0d ends=%0d", frames, errors, starts, ends);
        else
            $display("EDGE_RESULT=FAIL frames=%0d errors=%0d starts=%0d ends=%0d", frames, errors, starts, ends);
        $finish;
    end
endmodule
`default_nettype wire
