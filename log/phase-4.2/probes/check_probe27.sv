module check_probe27 #(parameter int unsigned N = 4) (input logic clk, output logic y);
  localparam int unsigned W = (N >= 2) ? $clog2(N) : 1;
  localparam logic [W-1:0] LAST = W'(N - 1);
  always_ff @(posedge clk) y <= (LAST == W'(0));
endmodule
