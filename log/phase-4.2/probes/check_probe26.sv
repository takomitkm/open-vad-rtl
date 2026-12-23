module check_probe26 #(parameter int unsigned N = 4) (input logic clk, output logic y);
  localparam bit P_OK = (N >= 2);
  generate
    if (P_OK) begin : g_ok
      always_ff @(posedge clk) y <= 1'b1;
    end else begin : g_bad
      always_ff @(posedge clk) y <= 1'b0;
    end
  endgenerate
  if (!P_OK) $error("CHECKFAIL_N");
endmodule
