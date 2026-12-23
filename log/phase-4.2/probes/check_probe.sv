module check_probe #(parameter int unsigned N = 4) (input logic a, output logic y);
  generate
    if (N < 2) begin : g_bad
      $error("bad N=%0d (must be >=2)", N);
    end else begin : g_ok
      assign y = a;
    end
  endgenerate
endmodule
