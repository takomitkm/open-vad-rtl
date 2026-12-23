module check_probe3 #(parameter int unsigned N = 4) (input logic a, output logic y);
  localparam bit PARAM_OK = (N >= 2);
  // synthesis translate_off
  initial begin
    if (!PARAM_OK) $fatal(1, "CHECKFAIL: bad N=%0d (must be >=2)", N);
  end
  // synthesis translate_on
  generate
    if (PARAM_OK) begin : g_ok
      assign y = a;
    end else begin : g_bad
      assign y = 1'b0;
    end
  endgenerate
endmodule
