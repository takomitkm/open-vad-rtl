module check_probe30 #(parameter int unsigned T = 0, parameter int unsigned W = 31)
  (input logic clk, input logic [W-1:0] e, output logic y);
  localparam logic [W-1:0] TT = T[W-1:0];
  logic ge, lt;
  /* verilator lint_off UNSIGNED */
  assign ge = (e >= TT);
  assign lt = (e < TT);
  /* verilator lint_on UNSIGNED */
  always_ff @(posedge clk) y <= ge ^ lt;
endmodule
