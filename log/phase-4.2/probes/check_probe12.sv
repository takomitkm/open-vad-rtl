module check_probe12 #(parameter int unsigned N = 4) (input logic a, output logic y);
  initial begin
    if (N < 2) $fatal(1, "P_OK");
  end
  assign y = a;
endmodule
