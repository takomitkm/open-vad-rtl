module check_probe19 #(parameter int unsigned N = 4) (input logic a, output logic y);
  generate
    if (N < 2) begin : g_bad
      initial $error("CHECKFAIL_N");
      assign y = 1'b0;
    end else begin : g_ok
      assign y = a;
    end
  endgenerate
endmodule
