module check_probe7 #(parameter int unsigned N = 4) (input logic a, output logic y);
  localparam int unsigned W = (N >= 2) ? N : 1;
  wire [(N >= 2) ? 0 : -1 : 0] dummy;
  assign y = a;
endmodule
