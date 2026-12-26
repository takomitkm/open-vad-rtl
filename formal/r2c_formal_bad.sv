// Phase 10B.12.1 bounded formal harness for the C-pipeline CANDIDATE (yosys + yosys-smtbmc + z3).
// Target: r2_tracker_c directly (the only new module; energy/thrs/fsm are frozen and covered
// separately by r2_formal on the full top + the top-level differential).
//
// Idiom matches formal/r2_formal.sv: inputs left FREE (not driven after initial), rst_n released
// by the clocked block, only IMMEDIATE assert/assume/cover inside always @(posedge clk), shadow
// regs instead of $past/$rose (yosys Verilog frontend does not support concurrent SVA).
//
// Shrunk geometry so burst/drain/warm-up are reachable in the depth budget: MIN_W=4 (power of
// two), MIN_K=2 => table depth 3; P_CUT=1 => head width 1, tail m=2. Schedule A, full form.
//
// SCOPE (recorded in the report): STRUCTURAL pipeline invariants + throughput contract are proven
// here; the multiset-conservation / k-th correctness comes from 12R.2 §1 + the top-level bit-exact
// differential vs the frozen golden (test_r2c_top.py). Both are cited.
`timescale 1ns/1ps
`default_nettype none
module r2c_formal_bad (input logic clk);
    localparam int unsigned MW = 4;
    localparam int unsigned MK = 2;   // depth 3
    localparam int unsigned PC = 1;   // head 1, tail m=2

    logic rst_n;
    logic load;            // FREE input (formal drives)
    logic [30:0] load_val; // FREE input

    wire        busy, running, draining, deciding, decide, done;
    wire [30:0] floor_q, floor_new;
    wire [7:0]  win_count;
    wire        overlap_fault;
    wire [7:0]  busy_cyc, busy_final, max_busy_obs;
    wire [30:0] h0, htop, t0, ttop;
    wire        c_v;

    r2_tracker_c #(.MIN_W(MW), .MIN_K(MK), .FLOOR_INIT(1_000_000),
                   .P_CUT(PC), .SCHED(1'b0), .FLOOR_FORM(1'b0)) u_trk (
        .clk(clk), .rst_n(rst_n), .load(load), .load_val(load_val),
        .busy(busy), .running_o(running), .draining_o(draining), .deciding_o(deciding),
        .decide(decide), .done(done), .floor(floor_q), .floor_new(floor_new),
        .win_count(win_count), .burst_len(),
        .overflow_sticky(), .max_busy_cycles(),
        .overlap_fault(overlap_fault), .busy_cyc(busy_cyc),
        .busy_final(busy_final), .max_busy_obs(max_busy_obs),
        .dbg_h0(h0), .dbg_htop(htop), .dbg_t0(t0), .dbg_ttop(ttop), .dbg_c_v(c_v));

    // cnt == win_count (port); tail/head taps via debug ports (no hierarchical refs —
    // yosys does not resolve `u.H[0]` into unpacked-array elements at parse time).
    wire [7:0]  cnt = win_count;

    // shadow registers (1-cycle history) instead of $past
    reg ready, p_decide, p_win_valid;
    reg [7:0] p_win;

    initial begin
        rst_n = 1'b0; ready = 1'b0; p_decide = 1'b0;
        p_win_valid = 1'b0; p_win = 8'd0;
    end
    always @(posedge clk) begin
        rst_n      <= 1'b1;
        ready      <= rst_n;
        p_decide   <= decide;
        p_win      <= win_count;
        p_win_valid<= rst_n;
    end

    // CADENCE ASSUMPTION (audio-rate contract of 12R.2 §4): a load only arrives when idle.
    always @(posedge clk) if (ready) begin
        if (busy) assume (!load);        // never load mid-active-phase
    end

    always @(posedge clk) if (ready) begin   // gate: skip until reset released (regs are X before)
        // P1 tail ascending (m=2 here: T[1] >= T[0]) and head ascending (P=1 trivially h0==htop)
        assert (ttop <= t0);   // NEGATIVE CONTROL: deliberately false
        assert (htop >= h0);
        // P2 busy == running|draining|deciding exactly
        assert (busy == (running | draining | deciding));
        // P3 phases one-hot
        assert (!(running && draining));
        assert (!(draining && deciding));
        assert (!(running && deciding));
        // P4 overlap_fault never fires under the cadence contract (lost-update proof)
        assert (!overlap_fault);
        // P6 window never shrinks
        if (p_win_valid) assert (!(win_count < p_win));
        // P7 warm-up guard: cnt<=MK => floor_new keeps floor
        if (cnt <= 8'(MK)) assert (floor_new == floor_q);
        // P8 decision-cycle lower bound: floor_new >= head max once enough elements
        if (decide && (cnt > 8'(MK))) assert (floor_new >= htop);
    end
    // P5 done == registered decide
    always @(posedge clk) if (ready) assert (done == p_decide);
    // NOTE: exact busy_cyc counting (must equal N+1/N+2) is proven authoritatively by the
    // top-level differential (test_r2c_top.py asserts busy_final per frame) rather than a
    // one-cycle-offset-prone immediate assertion here; P2+P3 above pin the phase one-hot and
    // busy==|phases, which is the structural half.

    // COVERS: the schedule is genuinely reachable (guards against vacuous passes)
    always @(posedge clk) begin
        cover (draining);
        cover (decide);
        cover (c_v);
        cover (done && (cnt > 8'(MK)));
    end
endmodule
`default_nettype wire
