`timescale 1ns/1ps
module post_synth_tb;
  logic clk=0, rst_n=0, sample_valid=0;
  logic signed [15:0] pcm_sample=0;
  wire frame_valid; wire [30:0] frame_energy; wire [7:0] frame_zcr;
  wire speech_active, speech_start, speech_end;
  pcm_vad_adv dut(.clk(clk), .rst_n(rst_n), .sample_valid(sample_valid), .pcm_sample(pcm_sample),
    .frame_valid(frame_valid), .frame_energy(frame_energy), .frame_zcr(frame_zcr),
    .speech_active(speech_active), .speech_start(speech_start), .speech_end(speech_end));
  always #5 clk = ~clk;
  integer i, errors=0;
  initial begin
    #12 rst_n=1; sample_valid=1; pcm_sample=16'sd1000;
    for (i=0;i<256;i=i+1) @(posedge clk);
    #1;
    if (frame_valid !== 1'b1) begin $display("POSTSYN_FAIL frame_valid=%b", frame_valid); errors=errors+1; end
    if (frame_energy !== 31'd1000000) begin $display("POSTSYN_FAIL energy=%0d", frame_energy); errors=errors+1; end
    if (frame_zcr !== 8'd0) begin $display("POSTSYN_FAIL zcr=%0d", frame_zcr); errors=errors+1; end
    if (errors==0) $display("POSTSYN_RESULT=PASS");
    else $display("POSTSYN_RESULT=FAIL errors=%0d", errors);
    $finish;
  end
endmodule
