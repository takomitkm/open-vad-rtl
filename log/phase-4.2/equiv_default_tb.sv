`timescale 1ns/1ps
module equiv_default_tb;
    logic clk = 1'b0;
    logic rst_n = 1'b0;
    logic sample_valid = 1'b0;
    logic signed [15:0] pcm_sample = 16'd0;
    wire frame_valid_new, speech_active_new, speech_start_new, speech_end_new;
    wire [30:0] frame_energy_new;
    wire frame_valid_ref, speech_active_ref, speech_start_ref, speech_end_ref;
    wire [30:0] frame_energy_ref;

    pcm_vad u_new (.clk(clk), .rst_n(rst_n), .sample_valid(sample_valid), .pcm_sample(pcm_sample),
                   .frame_valid(frame_valid_new), .frame_energy(frame_energy_new),
                   .speech_active(speech_active_new), .speech_start(speech_start_new), .speech_end(speech_end_new));
    pcm_vad_baseline u_ref (.clk(clk), .rst_n(rst_n), .sample_valid(sample_valid), .pcm_sample(pcm_sample),
                   .frame_valid(frame_valid_ref), .frame_energy(frame_energy_ref),
                   .speech_active(speech_active_ref), .speech_start(speech_start_ref), .speech_end(speech_end_ref));

    always #5 clk = ~clk;
    integer i, errors = 0;
    integer seed = 42;
    initial begin
        rst_n = 1'b0; sample_valid = 1'b0; pcm_sample = 16'd0;
        #1; @(posedge clk); #1;
        rst_n = 1'b1;
        for (i = 0; i < 20000; i = i + 1) begin
            sample_valid = (i % 17) != 0;
            pcm_sample = $random(seed);
            #1; @(posedge clk); #1;
            if (frame_valid_new !== frame_valid_ref || frame_energy_new !== frame_energy_ref ||
                speech_active_new !== speech_active_ref || speech_start_new !== speech_start_ref ||
                speech_end_new !== speech_end_ref) begin
                $display("EQUIV_FAIL at cycle %0d", i); errors = errors + 1;
                if (errors > 5) $finish;
            end
        end
        if (errors == 0) $display("EQUIV_RESULT=PASS cycles=20000 errors=0");
        else $display("EQUIV_RESULT=FAIL errors=%0d", errors);
        $finish;
    end
endmodule
