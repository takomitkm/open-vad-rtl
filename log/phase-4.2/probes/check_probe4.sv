module check_probe4 #(parameter int unsigned N = 4) (input logic a, output logic y);
  localparam bit PARAM_OK = (N >= 2);
  generate
    if (PARAM_OK) begin : g_ok
      assign y = a;
    end else begin : g_bad
      $error("CHECKFAIL: bad N=%0d (must be >=2)", N);
      assign y = 1'b0;
    end
  endgenerate
endmodule
