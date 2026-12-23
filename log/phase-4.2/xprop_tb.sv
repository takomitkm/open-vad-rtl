
`timescale 1ns/1ps
module xprop_tb;
    logic clk = 1'b0;
    logic rst_n = 1'b0;
    logic sample_valid = 1'b0;
    logic signed [15:0] pcm_sample = 16'hXXXX;
    wire frame_valid;
    wire [30:0] frame_energy;
    wire speech_active, speech_start, speech_end;

    pcm_vad #(.FRAME_LEN(4), .ONSET_THRESH(1000000), .OFFSET_THRESH(250000),
              .ONSET_FRAMES(2), .OFFSET_FRAMES(2)) u (
        .clk(clk), .rst_n(rst_n), .sample_valid(sample_valid), .pcm_sample(pcm_sample),
        .frame_valid(frame_valid), .frame_energy(frame_energy),
        .speech_active(speech_active), .speech_start(speech_start), .speech_end(speech_end));

    always #5 clk = ~clk;
    integer errors = 0;
    integer i;

    task tick;
        begin
            #1;
            @(posedge clk);
            #1;
        end
    endtask

    initial begin
        // 1. Reset with X inputs must produce fully known outputs and internal state.
        rst_n = 1'b0; sample_valid = 1'bX; pcm_sample = 16'hXXXX;
        tick();
        if (frame_valid !== 1'b0 || frame_energy !== 31'd0 ||
            speech_active !== 1'b0 || speech_start !== 1'b0 || speech_end !== 1'b0) begin
            $display("XPROP_FAIL reset outputs"); errors = errors + 1;
        end
        if (u.idx !== 4'd0 || u.acc !== 39'd0 || u.state !== 1'b0 ||
            u.onset_cnt !== 2'd0 || u.quiet_cnt !== 2'd0) begin
            $display("XPROP_FAIL reset internals"); errors = errors + 1;
        end

        // 2. Invalid sample with X data must not taint any state or output.
        rst_n = 1'b1; sample_valid = 1'b0; pcm_sample = 16'hXXXX;
        for (i = 0; i < 6; i = i + 1) tick();
        if (frame_valid !== 1'b0 || frame_energy !== 31'd0 ||
            u.idx !== 4'd0 || u.acc !== 39'd0) begin
            $display("XPROP_FAIL X invalid gap tainted state"); errors = errors + 1;
        end

        // 3. Valid samples with X data are not guaranteed to resolve; check only
        // that after a full reset the known-good path is clean.
        rst_n = 1'b0; sample_valid = 1'b0; pcm_sample = 16'd0;
        tick();
        sample_valid = 1'b1; pcm_sample = 16'sd1000;
        tick();                     // only this edge has rst_n=0
        rst_n = 1'b1;
        for (i = 0; i < 4; i = i + 1) tick();
        if (frame_valid !== 1'b1 || frame_energy !== 31'd1000000) begin
            $display("XPROP_FAIL post-X reset recovery"); errors = errors + 1;
        end

        if (errors == 0) $display("XPROP_RESULT=PASS checks=3 errors=0");
        else $display("XPROP_RESULT=FAIL errors=%0d", errors);
        $finish;
    end
endmodule
