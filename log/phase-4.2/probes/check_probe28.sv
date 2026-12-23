module check_probe28 #(parameter int unsigned N = 4) (input logic clk, output logic y);
  localparam bit P_OK = (N >= 2);
  localparam int unsigned SHIFT = $clog2(N);
  localparam int unsigned IDX_W = (P_OK && SHIFT >= 1) ? SHIFT : 1;
  localparam logic [IDX_W-1:0] LAST = IDX_W'(N - 1);
  generate
    if (P_OK) begin : g_ok
      always_ff @(posedge clk) y <= (LAST == IDX_W'(0));
    end else begin : g_bad
      $error("CHECKFAIL_N");
      always_ff @(posedge clk) y <= 1'b0;
    end
  endgenerate
endmodule
