module check_probe10 #(parameter int unsigned N = 4) (input logic a, output logic y);
  localparam bit P_OK = (N >= 2);
  generate
    if (P_OK) begin : g_ok
      assign y = a;
    end else begin : g_bad
      $fatal(1, "CHECKFAIL: illegal N=%0d", N);
      assign y = 1'b0;
    end
  endgenerate
endmodule
