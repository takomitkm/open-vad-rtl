module check_probe15 #(parameter int unsigned N = 4) (input logic a, output logic y);
  generate
    if (N < 2) begin : g_bad
      $error("CHECKFAIL_FRAME_LEN");
    end
  endgenerate
  initial begin
    if (N < 2) $fatal(1, "CHECKFAIL_FRAME_LEN");
  end
  assign y = a;
endmodule
