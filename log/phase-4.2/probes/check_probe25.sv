module check_probe25 #(parameter int unsigned N = 4) (input logic clk, output logic y);
`ifndef SYNTHESIS
  initial begin
    if (N < 2) begin
      $display("CHECKFAIL_N");
      $fatal(1, " ");
    end
  end
`endif
  generate
    if (N >= 2) begin : g_ok
      always_ff @(posedge clk) y <= 1'b1;
    end else begin : g_bad
      $error("CHECKFAIL_N");
      always_ff @(posedge clk) y <= 1'b0;
    end
  endgenerate
endmodule
