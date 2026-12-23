`ifdef SYNTHESIS
`define VAD_SYNTH
`endif
module check_probe6 #(parameter int unsigned N = 4) (input logic a, output logic y);
  localparam bit P_OK = (N >= 2);
`ifndef VAD_SYNTH
  initial begin
    if (!P_OK) $fatal(1, "CHECKFAIL: bad N=%0d (must be >=2)", N);
  end
`endif
  assign y = a;
endmodule
