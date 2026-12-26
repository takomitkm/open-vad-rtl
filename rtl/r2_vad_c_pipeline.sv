// Open VAD RTL — Phase 10B.12.1: C-architecture pipeline RTL CANDIDATE (experiment, NOT a
// replacement for the frozen rtl/r2_vad.sv; frozen baseline SHA 260983b1... untouched).
//
// Architecture per docs/phase-10b.12r.2-proof-corrections.md (12R.2 / 12R.2.1):
//   * state-partitioned 2-stage tracker: Stage 1 maintains the ascending p-entry head H
//     (L[0..p-1]) with II=1; the displaced carry c(t)=max(x(t),H[0..p-1]) is registered
//     (c_reg/c_v); Stage 2 consumes c(t-1) in the SAME cycle, maintaining the ascending
//     (9-p)-entry tail T (L[p..8]) as a full keep-smallest-(9-p) insertion.
//   * drain cycle consumes c_reg(N)=c(N-1) -> completed tail T(N+1); floor = post-drain
//     max(H[p-1], T[m-1]), m=9-p (full form), or the top-two shortcut
//     max(H[p-1], T[m-2], min(T[m-1], c_reg)) evaluated from PRE-drain registers (shortcut
//     form; the 12R.2.1-falsified min(T_max,c) is NOT used). The shortcut is meaningful only
//     for Schedule A: Schedule B's decision cycle already sees the drained register, so
//     FLOOR_FORM=1 degenerates to the full expression for SCHED=1 (asserted in RTL).
//   * Schedule A (SCHED=0): decide combinationally IN the drain cycle -> active busy =
//     N + 1 = 129 for N=128; frame_valid (registered done) at cycle N+2 = 130.
//   * Schedule B (SCHED=1): drain, then a separate decision cycle -> busy = N + 2 = 130;
//     frame_valid at N+3 = 131.
//   * verification telemetry (candidate-side; the frozen RTL is NOT reused for this):
//     busy_cyc      - per-burst counter, increments ONLY while (running||draining||deciding);
//                     cleared AT the load edge; the registered done/frame_valid output cycle
//                     is NOT counted.
//     busy_final    - busy_cyc value latched at the decision edge (= N+1 (A) / N+2 (B)).
//     max_busy_obs  - peak busy_final since reset (REAL measured busy, cf. frozen
//                     max_busy_cycles which records the PLANNED cnt_new at load).
//     overlap_fault - sticky: load && (running || draining || deciding) (covers drain/decide,
//                     which the frozen overflow_sticky does not watch).
// Non-tracker modules (energy, thrs, fsm) are INSTANTIATED FROM the frozen rtl/r2_vad.sv file
// (compile-order: pass r2_vad.sv first). No width or algorithm semantic changes.
//
// Constraints checked: MIN_W power-of-two (ring index arithmetic), 1 <= P_CUT <= 8,
// m = 9 - P_CUT >= 1 (shortcut requires m >= 2 -> enforced where used).
`timescale 1ns/1ps
`default_nettype none
/* verilator lint_off DECLFILENAME */   // multiple modules in one file (repo idiom)

// ---------------------------------------------------------------------------
// r2_tracker_c — state-partitioned II=1 pipeline tracker CANDIDATE.
// External contract (ports, warm-up guard, burst_len/win_count/max_busy semantics)
// is IDENTICAL to the frozen r2_tracker; only the internal schedule changes.
// ---------------------------------------------------------------------------
module r2_tracker_c #(
    parameter int unsigned MIN_W      = 128,
    parameter int unsigned MIN_K      = 8,          // k-th smallest, 0-based => table depth MIN_K+1
    parameter int unsigned FLOOR_INIT = 1_000_000,
    parameter int unsigned P_CUT      = 4,          // head width p, tail width m = MIN_K+1-p
    parameter bit          SCHED      = 1'b0,       // 0 = Schedule A (decide in drain cycle)
                                                    // 1 = Schedule B (separate decision cycle)
    parameter bit          FLOOR_FORM = 1'b0        // 0 = full post-drain; 1 = top-two shortcut (A only)
) (
    input  logic        clk,
    input  logic        rst_n,
    input  logic        load,          // one cycle: energy_complete (append + start burst)
    input  logic [30:0] load_val,      // E(t) to append
    output logic        busy,          // running || draining || deciding (frame-cadence view)
    output logic        running_o,
    output logic        draining_o,
    output logic        deciding_o,
    output logic        decide,        // COMBINATIONAL: this cycle is the frame's decision cycle
    output logic        done,          // REGISTERED one-cycle pulse (decide+1)
    output logic [30:0] floor,         // registered floor (updated at the decide edge)
    output logic [30:0] floor_new,     // combinational: value floor takes at the decide edge
    output logic [7:0]  win_count,     // current window size (post-append, <= W)
    output logic [7:0]  burst_len,     // planned burst length (= cnt at load)
    output logic        overflow_sticky,  // frozen parity: load && running ever seen
    output logic [7:0]  max_busy_cycles,  // frozen parity: PEAK PLANNED cnt_new since reset
    // ---- candidate verification telemetry (NOT the frozen planned-length signal) ----
    output logic        overlap_fault,    // sticky: load && (running || draining || deciding)
    output logic [7:0]  busy_cyc,         // live per-burst ACTIVE cycle counter
    output logic [7:0]  busy_final,       // busy_cyc latched at the decision edge
    output logic [7:0]  max_busy_obs,     // peak busy_final since reset (real measured)
    // ---- structural debug taps (verification/formal only; constant wiring, no logic) ----
    output logic [30:0] dbg_h0,          // H[0]   (head min)
    output logic [30:0] dbg_htop,        // H[P-1] (head max)
    output logic [30:0] dbg_t0,          // T[0]   (tail min)
    output logic [30:0] dbg_ttop,        // T[M-1] (tail max)
    output logic        dbg_c_v
);
    localparam int unsigned PTR_W = $clog2(MIN_W);
    localparam int unsigned P     = P_CUT;
    localparam int unsigned M     = MIN_K + 1 - P_CUT;   // tail width m = 9 - p
    localparam logic [30:0] SENTINEL = 31'h7FFF_FFFF;    // > max energy 2^30

`ifndef SYNTHESIS
    initial begin
        if (!((MIN_W >= 2) && ((MIN_W & (MIN_W - 1)) == 0) && (MIN_K < MIN_W)))
            $fatal(1, "r2_tracker_c: MIN_W must be power of two and MIN_K < MIN_W");
        if (!((P_CUT >= 1) && (P_CUT <= MIN_K)))
            $fatal(1, "r2_tracker_c: P_CUT out of range 1..MIN_K");
        if ((SCHED == 1'b1) && (FLOOR_FORM == 1'b1))
            $fatal(1, "r2_tracker_c: shortcut form is Schedule A only (B: use FLOOR_FORM=0)");
        if ((FLOOR_FORM == 1'b1) && (M < 2))
            $fatal(1, "r2_tracker_c: top-two shortcut requires tail width m >= 2");
    end
`endif

    // ---- ring (identical to frozen r2_tracker) ----
    logic [30:0]      win [0:MIN_W-1];
    logic [PTR_W-1:0] wr_ptr;
    logic [7:0]       cnt;              // window size after last append

    logic [PTR_W-1:0] scan;             // ring index of the burst's current element
    logic [7:0]       sc;               // input-cycle counter 0..burst_total-1
    logic [7:0]       burst_total;      // = cnt captured at load
    logic             running, draining, deciding;

    // ---- state partitions ----
    logic [30:0] H      [0:P-1];        // ascending head, |H| = p
    logic [30:0] H_next [0:P-1];
    logic [30:0] T      [0:M-1];        // ascending tail, |T| = m
    logic [30:0] T_next [0:M-1];
    logic [30:0] carry1 [0:P];          // stage-1 cascade: carry1[0]=x, carry1[P]=c(t)
    logic [30:0] c_reg;                 // registered carry from stage 1
    logic        c_v;                   // c_reg holds an unconsumed carry

    // ---- telemetry ----
    logic       overflow_q, overlap_q;
    logic [7:0] max_busy;
    logic [7:0] busy_q, busy_fin, max_obs;

    logic [7:0]       cnt_new;
    logic [PTR_W-1:0] oldest;
    assign cnt_new = (cnt < 8'(MIN_W)) ? (cnt + 8'd1) : 8'(MIN_W);
    assign oldest  = PTR_W'((wr_ptr + PTR_W'(1)) - PTR_W'(cnt_new));

    logic [30:0] rd_val;
    assign rd_val = win[scan];

    // ---- Stage 1: head insertion (indices 0..p-1 of the frozen recurrence) ----
    always_comb begin
        carry1[0] = rd_val;
        for (int i = 0; i < int'(P); i++) begin
            if (carry1[i] < H[i]) begin
                H_next[i]    = carry1[i];
                carry1[i+1]  = H[i];
            end else begin
                H_next[i]    = H[i];
                carry1[i+1]  = carry1[i];
            end
        end
    end

    // ---- Stage 2: full keep-smallest-m tail insertion of the registered carry ----
    always_comb begin
        logic [30:0] cr2;
        cr2 = c_reg;
        for (int j = 0; j < int'(M); j++) begin
            if (cr2 < T[j]) begin
                T_next[j] = cr2;
                cr2       = T[j];
            end else begin
                T_next[j] = T[j];
            end
        end
    end

    // ---- decision schedule ----
    logic input_last;                   // this cycle finishes the input burst (edge -> draining)
    assign input_last = running  && (sc == (burst_total - 8'd1));
    assign decide     = (SCHED == 1'b0) ? draining : deciding;

    // ---- final k-th extraction (both forms, selected at the decision cycle) ----
    // Head reads the REGISTERED H: during the drain cycle stage 1 sees a stale `scan` slot, so
    // H_next is garbage then and must not feed the decision (12R.2 ledger: H(N) is complete at
    // the edge entering the drain cycle). T is read post-insertion (A: combinational drain
    // result; B: registered tail in the decision cycle).
    logic [30:0] kth_full, kth_short, kth_reg;
    assign kth_full  = (H[P-1] > T_next[M-1]) ? H[P-1] : T_next[M-1];   // A: drain-cycle comb tail
    assign kth_reg   = (H[P-1] > T[M-1])      ? H[P-1] : T[M-1];        // B: registered drained tail
    assign kth_short =
        (((T[M-2] > ((c_reg < T[M-1]) ? c_reg : T[M-1])) ? T[M-2]
                                                         : ((c_reg < T[M-1]) ? c_reg : T[M-1]))
         > H[P-1])
        ? ((T[M-2] > ((c_reg < T[M-1]) ? c_reg : T[M-1])) ? T[M-2]
                                                           : ((c_reg < T[M-1]) ? c_reg : T[M-1]))
        : H[P-1];
    logic [30:0] kth_sel;
    assign kth_sel = (SCHED == 1'b0) ? ((FLOOR_FORM == 1'b0) ? kth_full : kth_short) : kth_reg;
    assign floor_new = (cnt > 8'(MIN_K)) ? kth_sel : floor;

    assign win_count    = cnt;
    assign burst_len    = burst_total;
    assign busy         = running | draining | deciding;
    assign running_o    = running;
    assign draining_o   = draining;
    assign deciding_o   = deciding;
    assign overflow_sticky  = overflow_q;
    assign max_busy_cycles  = max_busy;
    assign overlap_fault    = overlap_q;
    assign busy_cyc         = busy_q;
    assign busy_final       = busy_fin;
    assign max_busy_obs     = max_obs;
    assign dbg_h0           = H[0];
    assign dbg_htop         = H[P-1];
    assign dbg_t0           = T[0];
    assign dbg_ttop         = T[M-1];
    assign dbg_c_v          = c_v;

    // ---- telemetry registers ----
    always_ff @(posedge clk) begin
        if (!rst_n) begin
            overflow_q <= 1'b0;
            overlap_q  <= 1'b0;
            max_busy   <= '0;
            busy_q     <= '0;
            busy_fin   <= '0;
            max_obs    <= '0;
        end else begin
            if (load && running) overflow_q <= 1'b1;               // frozen parity
            if (load && (running | draining | deciding)) overlap_q <= 1'b1;
            if (load && (cnt_new > max_busy)) max_busy <= cnt_new; // frozen parity (planned)
            // busy_cyc: cleared AT the load edge (no active cycle completed yet); +1 per
            // ACTIVE cycle. At the decide edge busy_fin latches busy_q + 1 (the decide cycle
            // itself is active). The registered done/frame_valid output cycle is NOT active,
            // so it is never counted (12R.2.1: busy = N+1 (A) / N+2 (B); output excluded).
            if (load)               busy_q <= 8'd0;
            else if (busy)          busy_q <= busy_q + 8'd1;
            if (decide) begin
                busy_fin <= busy_q + 8'd1;
                if ((busy_q + 8'd1) > max_obs) max_obs <= busy_q + 8'd1;
            end
        end
    end

    always_ff @(posedge clk) begin
        if (!rst_n) done <= 1'b0;
        else        done <= decide;
    end

    // ---- state update ----
    always_ff @(posedge clk) begin
        if (!rst_n) begin
            wr_ptr      <= '0;
            cnt         <= '0;
            running     <= 1'b0;
            draining    <= 1'b0;
            deciding    <= 1'b0;
            sc          <= '0;
            burst_total <= '0;
            scan        <= '0;
            c_reg       <= '0;
            c_v         <= 1'b0;
            floor       <= FLOOR_INIT[30:0];
            for (int i = 0; i < int'(P); i++) H[i] <= SENTINEL;
            for (int j = 0; j < int'(M); j++) T[j] <= SENTINEL;
        end else if (load) begin
            win[wr_ptr] <= load_val;
            cnt         <= cnt_new;
            scan        <= oldest;
            burst_total <= cnt_new;
            wr_ptr      <= wr_ptr + PTR_W'(1);
            sc          <= '0;
            running     <= 1'b1;
            draining    <= 1'b0;
            deciding    <= 1'b0;
            c_v         <= 1'b0;
            for (int i = 0; i < int'(P); i++) H[i] <= SENTINEL;
            for (int j = 0; j < int'(M); j++) T[j] <= SENTINEL;
        end else if (running) begin
            // cycle k = sc+1: stage1 consumes x(sc); stage2 consumes c_reg=c(sc-1) if valid.
            for (int i = 0; i < int'(P); i++) H[i] <= H_next[i];
            c_reg <= carry1[P];
            c_v   <= 1'b1;
            if (c_v) begin
                for (int j = 0; j < int'(M); j++) T[j] <= T_next[j];
            end
            scan <= scan + PTR_W'(1);
            sc   <= sc + 8'd1;
            if (input_last) begin
                running  <= 1'b0;
                draining <= 1'b1;
            end
        end else if (draining) begin
            // the single drain cycle consumes c_reg = c(N-1) (c_v must be 1 here).
            for (int j = 0; j < int'(M); j++) T[j] <= T_next[j];
            c_v <= 1'b0;
            if (SCHED == 1'b0) begin
                // Schedule A: decision happens NOW. kth_sel = kth_full (oracle form) or kth_short.
                draining <= 1'b0;
                if (cnt > 8'(MIN_K)) floor <= kth_sel;
            end else begin
                draining <= 1'b0;
                deciding <= 1'b1;
            end
        end else if (deciding) begin
            // Schedule B: decision reads the drained registered tail (kth_reg == kth_sel here).
            deciding <= 1'b0;
            if (cnt > 8'(MIN_K)) floor <= kth_sel;
        end
    end
endmodule

// ---------------------------------------------------------------------------
// r2_vad_c — top integration of the CANDIDATE tracker with the frozen
// r2_energy / r2_thrs / r2_fsm (instantiated from rtl/r2_vad.sv, compiled first).
// Same handshake and output cadence as r2_vad; extra debug outputs for the
// busy-cycle forensics (busy_final must equal N+1 / N+2 and overlap_fault stay 0).
// ---------------------------------------------------------------------------
module r2_vad_c #(
    parameter int unsigned FRAME_LEN       = 256,
    parameter int unsigned SAMPLE_W        = 16,
    parameter int unsigned ONSET_T_ABS     = 1_000_000,
    parameter int unsigned SUS_T_ABS       = 250_000,
    parameter int unsigned SUS_T_MAX       = 16_000_000,
    parameter int unsigned K_ON_SHIFT      = 2,
    parameter int unsigned K_SUS_SHIFT     = 1,
    parameter int unsigned MIN_W           = 128,
    parameter int unsigned MIN_K           = 8,
    parameter int unsigned ONSET_FRAMES    = 3,
    parameter int unsigned HANGOVER_FRAMES = 16,
    parameter int unsigned RELEASE_CONFIRM = 8,
    parameter int unsigned P_CUT           = 4,
    parameter bit          SCHED           = 1'b0,
    parameter bit          FLOOR_FORM      = 1'b0
) (
    input  logic                        clk,
    input  logic                        rst_n,
    input  logic                        sample_valid,
    input  logic signed [SAMPLE_W-1:0]  pcm_sample,
    output logic                        frame_valid,
    output logic [2*SAMPLE_W-2:0]       frame_energy,
    output logic                        speech_active,
    output logic                        speech_start,
    output logic                        speech_end,
    output logic [30:0]                 floor,
    output logic [32:0]                 thr_on,
    output logic [23:0]                 thr_quiet,
    output logic [2:0]                  state,
    output logic [1:0]                  c_on,
    output logic [4:0]                  hang_cnt,
    output logic [3:0]                  c_rel,
    output logic                        tracker_busy,
    output logic [7:0]                  win_count,
    output logic [7:0]                  burst_len,
    output logic                        overflow_sticky,
    output logic [7:0]                  max_busy_cycles,
    // candidate telemetry
    output logic                        overlap_fault,
    output logic [7:0]                  busy_cyc,
    output logic [7:0]                  busy_final,
    output logic [7:0]                  max_busy_obs
);
    logic                  energy_complete;
    logic [2*SAMPLE_W-2:0] energy_next;
    logic [2*SAMPLE_W-2:0] energy_latched;

    logic                  t_decide;
    logic                  t_busy;
    logic [30:0]           floor_new;
    logic [7:0]            t_cnt;
    logic [7:0]            t_blen;
    logic [30:0]           floor_q;
    logic [32:0]           thr_on_dec;
    logic [23:0]           thr_quiet_dec;

    r2_energy #(.FRAME_LEN(FRAME_LEN), .SAMPLE_W(SAMPLE_W)) u_energy (
        .clk(clk), .rst_n(rst_n), .sample_valid(sample_valid), .pcm_sample(pcm_sample),
        .energy_complete(energy_complete), .energy_next(energy_next));

    /* verilator lint_off PINCONNECTEMPTY */   // phase/done outputs intentionally unconnected here
    r2_tracker_c #(.MIN_W(MIN_W), .MIN_K(MIN_K), .FLOOR_INIT(ONSET_T_ABS),
                   .P_CUT(P_CUT), .SCHED(SCHED), .FLOOR_FORM(FLOOR_FORM)) u_tracker (
        .clk(clk), .rst_n(rst_n), .load(energy_complete), .load_val(energy_next),
        .busy(t_busy), .running_o(), .draining_o(), .deciding_o(),
        .decide(t_decide), .done(),
        .floor(floor_q), .floor_new(floor_new),
        .win_count(t_cnt), .burst_len(t_blen),
        .overflow_sticky(overflow_sticky), .max_busy_cycles(max_busy_cycles),
        .overlap_fault(overlap_fault), .busy_cyc(busy_cyc),
        .busy_final(busy_final), .max_busy_obs(max_busy_obs),
        .dbg_h0(), .dbg_htop(), .dbg_t0(), .dbg_ttop(), .dbg_c_v());
    /* verilator lint_on PINCONNECTEMPTY */

    r2_thrs #(.ONSET_T_ABS(ONSET_T_ABS), .SUS_T_ABS(SUS_T_ABS), .SUS_T_MAX(SUS_T_MAX),
              .K_ON_SHIFT(K_ON_SHIFT), .K_SUS_SHIFT(K_SUS_SHIFT)) u_thrs (
        .floor(floor_new), .thr_on(thr_on_dec), .thr_quiet(thr_quiet_dec));

    r2_fsm #(.ONSET_FRAMES(ONSET_FRAMES), .HANGOVER_FRAMES(HANGOVER_FRAMES),
             .RELEASE_CONFIRM(RELEASE_CONFIRM)) u_fsm (
        .clk(clk), .rst_n(rst_n), .step(t_decide), .energy(energy_latched),
        .thr_on(thr_on_dec), .thr_quiet(thr_quiet_dec),
        .state(state), .speech_active(speech_active),
        .speech_start(speech_start), .speech_end(speech_end),
        .c_on(c_on), .hang_cnt(hang_cnt), .c_rel(c_rel));

    assign tracker_busy = t_busy;
    assign win_count    = t_cnt;
    assign burst_len    = t_blen;

    always_ff @(posedge clk) begin
        if (!rst_n) energy_latched <= '0;
        else if (energy_complete) energy_latched <= energy_next;
    end

    assign floor = floor_q;

    always_ff @(posedge clk) begin
        if (!rst_n) begin
            frame_valid  <= 1'b0;
            frame_energy <= '0;
            thr_on       <= 33'(ONSET_T_ABS) << K_ON_SHIFT;
            thr_quiet    <= 24'd2_000_000;
        end else begin
            frame_valid  <= t_decide;
            if (t_decide) begin
                frame_energy <= energy_latched;
                thr_on       <= thr_on_dec;
                thr_quiet    <= thr_quiet_dec;
            end
        end
    end
endmodule

`default_nettype wire
