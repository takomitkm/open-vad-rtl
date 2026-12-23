module check_probe11 #(parameter int unsigned N = 4) (input logic a, output logic y);
  localparam bit P_OK = (N >= 2);
  generate
    if (P_OK) begin : g_ok
      assign y = a;
    end else begin : g_bad
      $error("CHECKFAIL_A");
      $error("CHECKFAIL_B");
      assign y = 1'b0;
    end
  endgenerate
endmodule
