module check_probe5 #(parameter int unsigned N = 4) (input logic a, output logic y);
  localparam bit P_OK = (N >= 2);
  // synthesis translate_off
  initial begin
    if (!P_OK) $fatal(1, "CHECKFAIL: bad N=%0d (must be >=2)", N);
  end
  // synthesis translate_on
  assign y = a;
endmodule
