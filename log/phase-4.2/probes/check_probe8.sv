module check_probe8 #(parameter int unsigned N = 4) (input logic a, output logic y);
  localparam bit P_OK = (N >= 2);
  generate
    if (P_OK) begin : g_ok
      assign y = a;
    end else begin : g_bad
      $error("CHECKFAIL: illegal N=%0d", N);
      assign y = 1'b0;
    end
  endgenerate
endmodule
