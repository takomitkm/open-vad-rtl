module check_probe13 #(parameter int unsigned N = 4) (input logic a, output logic y);
  generate
    if (N < 2) begin : g_bad
      $error("CHECKFAIL_FRAME_LEN");
      assign y = 1'b0;
    end else begin : g_ok
      assign y = a;
    end
  endgenerate
  initial begin
    if (N < 2) $fatal(1, "CHECKFAIL_FRAME_LEN");
  end
endmodule
