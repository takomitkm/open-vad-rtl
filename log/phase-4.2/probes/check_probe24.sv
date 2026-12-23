module check_probe24 #(parameter int unsigned N = 4) (input logic clk, input logic a, output logic y);
  localparam bit P_OK = (N >= 2);
  generate
    if (P_OK) begin : g_ok
      always_ff @(posedge clk) y <= a;
    end else begin : g_bad
      $error("CHECKFAIL_N");
      always_ff @(posedge clk) y <= 1'b0;
    end
  endgenerate
`ifndef SYNTHESIS
  initial begin
    if (!P_OK) begin
      $display("CHECKFAIL_N");
      $fatal(1, " ");
    end
  end
`endif
endmodule
