module check_probe2 #(parameter int unsigned N = 4) (input logic a, output logic y);
  function automatic void check_params();
    if (N < 2) $fatal(1, "CHECKFAIL: bad N=%0d (must be >=2)", N);
  endfunction
  initial check_params();
  assign y = a;
endmodule
