module check_probe16 #(parameter int unsigned N = 4) (input logic a, output logic y);
  generate
    if (N < 2) begin : g_bad
      $error("CHECKFAIL_FRAME_LEN");
    end
  endgenerate
`ifndef SYNTHESIS
  initial begin
    if (N < 2) $fatal(1, "CHECKFAIL_FRAME_LEN");
  end
`endif
  assign y = a;
endmodule
