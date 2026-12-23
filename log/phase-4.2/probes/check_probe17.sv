module check_probe17 #(parameter int unsigned N = 4) (input logic a, output logic y);
  generate
    if (N < 2) begin : g_bad
      $error("CHECKFAIL_N");
    end
  endgenerate
  generate
    if (N >= 2) begin : g_ok
      assign y = a;
    end else begin : g_bad2
      assign y = 1'b0;
    end
  endgenerate
endmodule
