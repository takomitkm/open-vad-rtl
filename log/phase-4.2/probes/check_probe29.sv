module check_probe29 #(parameter int unsigned T = 0, parameter int unsigned W = 31)
  (input logic clk, input logic [W-1:0] e, output logic y);
  localparam logic [W-1:0] TT = T[W-1:0];
  logic ge, lt;
  always_comb begin
    if (TT == '0) ge = 1'b1;
    else if (~(|TT)) ge = 1'b1;
    else ge = (e >= TT);
    if (TT == '0) lt = 1'b0;
    else if (~(|TT)) lt = 1'b0;
    else lt = (e < TT);
  end
  always_ff @(posedge clk) y <= ge ^ lt;
endmodule
