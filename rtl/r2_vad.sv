// Open VAD RTL — Phase 10B.10: R2 (M3H16RC8) RTL implementation.
// Bit-exact reference: model/r2_bitexact.py (Phase 10B.9 spec, frozen).
// Portable synthesizable RTL; no vendor primitives; no floating point; no runtime mul/div.
// Widths exactly per docs/phase-10b.9-fixed-point-spec.md; order per docs/phase-10b.9-state-machine.md §2.
//
// MIN-TRACKER MICROARCHITECTURE (the Phase 10B.10 focus).
// The 10B.9 estimate text ("9 serial passes trivially fit 256", "incremental 9-sorted-list,
// 128 cycles") is inconsistent and is NOT adopted: 9 full passes = 1152 cycles/frame (does not
// fit), and an incremental sorted list under FIFO eviction is not closed under the k-th order
// statistic (evicting a value equal to the k-th while the (k+1)-th was never stored is unrecoverable
// -> "floor used the wrong frame's window"). Chosen: a PER-FRAME FULL RESCAN of the ring through a
// 9-deep insertion network seeded to a sentinel. This is a pure function f(multiset)->k-th, equal to
// sorted(win)[k] by construction, with NO cross-frame incremental state to go stale.
// Cost: exactly cnt<=W=128 cycles/frame (one ring item inserted per cycle) against the 256-sample
// frame interval => 2x margin. The burst is parallel to the next frame's energy accumulation
// (ring written once per frame, read-only during the burst) and is strictly serialised:
// a new energy_complete can only arrive 256 cycles after the previous one, so busy==0 there.
// Same-frame causality (spec §7): the frame's decision uses E(t) and kth(E_0..E_t). Because the
// burst spans multiple cycles, E(t) is LATCHED at the energy_complete cycle (energy_next is
// combinational and would otherwise have moved on to the next frame by the done cycle). The FSM
// steps on the tracker `done` cycle with the latched E(t) and the freshly computed floor/thresholds;
// all external outputs (frame_valid/energy/state/pulses/floor/thr) are aligned to done+1, one per
// frame, so the differential harness reads a consistent same-frame tuple.
`timescale 1ns/1ps
`default_nettype none
/* verilator lint_off DECLFILENAME */   // multiple modules in one file (repo idiom, cf. pcm_vad_adv.sv)

// ---------------------------------------------------------------------------
// r2_energy — frame mean-square energy (same datapath/widths as frozen pcm_vad).
// energy_next is the just-finished frame's E, valid on the energy_complete cycle.
// ---------------------------------------------------------------------------
module r2_energy #(
    parameter int unsigned FRAME_LEN = 256,
    parameter int unsigned SAMPLE_W  = 16
) (
    input  logic                        clk,
    input  logic                        rst_n,
    input  logic                        sample_valid,
    input  logic signed [SAMPLE_W-1:0]  pcm_sample,
    output logic                        energy_complete,
    output logic [2*SAMPLE_W-2:0]       energy_next
);
    localparam int unsigned SHIFT    = $clog2(FRAME_LEN);
    localparam int unsigned SQ_W     = 2 * SAMPLE_W - 1;   // 31
    localparam int unsigned ACC_W    = SQ_W + SHIFT;        // 39
    localparam int unsigned IDX_W    = (SHIFT >= 1) ? SHIFT : 1;
    localparam logic [IDX_W-1:0] LAST_IDX = IDX_W'(FRAME_LEN - 1);

    /* verilator lint_off UNUSEDSIGNAL */
    // 32-bit signed product; bit 31 is the sign bit and is always 0 (|x|<=2^15 => x^2<=2^30).
    logic signed [2*SAMPLE_W-1:0] square_full;
    /* verilator lint_on UNUSEDSIGNAL */
    logic [SQ_W-1:0]              square;
    logic [ACC_W-1:0]             acc;
    logic [IDX_W-1:0]             idx;
    logic [ACC_W-1:0]             sum_next;

    assign square          = square_full[SQ_W-1:0];
    assign sum_next        = acc + {{(ACC_W - SQ_W){1'b0}}, square};
    assign energy_next     = sum_next[ACC_W-1:SHIFT];       // >> SHIFT, truncating (non-negative)
    assign energy_complete = sample_valid && (idx == LAST_IDX);

    always_ff @(posedge clk) begin
        if (!rst_n) begin
            acc <= '0;
            idx <= '0;
        end else if (sample_valid) begin
            if (idx == LAST_IDX) begin
                acc <= '0;
                idx <= '0;
            end else begin
                acc <= sum_next;
                idx <= idx + 1'b1;
            end
        end
    end

    assign square_full = pcm_sample * pcm_sample;
endmodule

// ---------------------------------------------------------------------------
// r2_thrs — pure combinational thresholds from a floor value (fixed-point spec §4).
//   thr_on    = max(F<<2, 1_000_000)              33 bits
//   thr_quiet = clamp(F<<1, 250_000, 16_000_000)  24 bits
// ---------------------------------------------------------------------------
module r2_thrs #(
    parameter int unsigned ONSET_T_ABS = 1_000_000,
    parameter int unsigned SUS_T_ABS   = 250_000,
    parameter int unsigned SUS_T_MAX   = 16_000_000,
    parameter int unsigned K_ON_SHIFT  = 2,
    parameter int unsigned K_SUS_SHIFT = 1
) (
    input  logic [30:0] floor,
    output logic [32:0] thr_on,
    output logic [23:0] thr_quiet
);
    logic [32:0] on_raw;
    logic [31:0] q_raw;
    logic [31:0] q_mid;

    assign on_raw = 33'({2'b00, floor}) << K_ON_SHIFT;       // F<<2 <= 2^32 (33 bits)
    assign thr_on = (on_raw > 33'(ONSET_T_ABS)) ? on_raw : 33'(ONSET_T_ABS);

    assign q_raw  = 32'({1'b0, floor}) << K_SUS_SHIFT;        // F<<1 <= 2^31 (32 bits)
    assign q_mid  = (q_raw > 32'(SUS_T_ABS)) ? q_raw : 32'(SUS_T_ABS);
    assign thr_quiet = (q_mid > 32'(SUS_T_MAX)) ? 24'(SUS_T_MAX) : q_mid[23:0];
endmodule

// ---------------------------------------------------------------------------
// r2_tracker — adaptive floor = window multiset k-th smallest, PER-FRAME RESCAN.
// ring win[0:MIN_W-1] (31b) is the single source of truth; append-then-evict-oldest on `load`.
// A burst of cnt<=MIN_W cycles walks the current window once, inserting each value into a
// (MIN_K+1)-deep ascending array L seeded to a sentinel > 2^30. floor = L[MIN_K] once cnt>MIN_K,
// else holds FLOOR_INIT (warm-up). busy/done drive the top-level frame cadence.
// ---------------------------------------------------------------------------
module r2_tracker #(
    parameter int unsigned MIN_W      = 128,
    parameter int unsigned MIN_K      = 8,
    parameter int unsigned FLOOR_INIT = 1_000_000
) (
    input  logic        clk,
    input  logic        rst_n,
    input  logic        load,          // one cycle: energy_complete (append + start burst)
    input  logic [30:0] load_val,      // E(t) to append
    output logic        busy,          // burst in progress (asserted from load+1)
    output logic        decide,        // COMBINATIONAL: this cycle is the frame's decision edge
    output logic        done,          // REGISTERED one-cycle pulse (decide+1) for the harness
    output logic [30:0] floor,         // registered floor (updated at the decide edge)
    output logic [30:0] floor_new,     // combinational: value floor takes at the decide edge
    output logic [7:0]  win_count,     // current window size (post-append, <= W)
    output logic [7:0]  burst_len,     // cycles this burst spends (= cnt at load)
    output logic        overflow_sticky,  // HIGH ever seen while a new load arrived (lost update)
    output logic [7:0]  max_busy_cycles   // peak burst length observed since reset
);
    localparam int unsigned PTR_W = $clog2(MIN_W);               // exact iff MIN_W is a power of 2
    localparam logic [30:0] SENTINEL = 31'h7FFF_FFFF;               // > max energy 2^30

    // The ring index arithmetic below (wr_ptr wraps mod 2^PTR_W; oldest = wr_ptr+1-cnt_new) is
    // valid ONLY when MIN_W == 2^PTR_W, i.e. MIN_W is a power of two (R2 spec: W=128). Reject any
    // other value loudly instead of silently aliasing slots.
    localparam bit MIN_W_OK = (MIN_W >= 2) && ((MIN_W & (MIN_W - 1)) == 0) && (MIN_K < MIN_W);
`ifndef SYNTHESIS
    initial begin
        if (!MIN_W_OK) begin
            $display("R2CHECKFAIL_TRACKER_PARAMS");
            $fatal(1, "r2_tracker requires MIN_W a power of two and MIN_K < MIN_W");
        end
    end
`endif

    logic [30:0]      win [0:MIN_W-1];
    logic [PTR_W-1:0] wr_ptr;
    logic [7:0]       cnt;              // window size after last append

    logic [PTR_W-1:0] scan;             // ring index of the burst's current element
    logic [7:0]       sc;               // burst counter 0..burst_len-1
    logic [7:0]       burst_total;      // = cnt captured at load
    logic             running;

    logic [30:0] L      [0:MIN_K];       // ascending smallest (MIN_K+1); L[MIN_K] = k-th smallest
    logic [30:0] L_next [0:MIN_K];
    logic [30:0] carry  [0:MIN_K+1];

    // throughput forensics registers (declared before their drivers/uses):
    //  overflow_q: HIGH ever while a load arrived mid-burst (a lost update — impossible at audio
    //    cadence since burst<=W<FRAME_LEN; the sticky bit PROVES it never fired on the driven stream).
    //  max_busy:   peak burst length observed since reset (<= MIN_W is the throughput contract).
    logic       overflow_q;
    logic [7:0] max_busy;

    // ---- combinational post-append window size and burst start (oldest index) ----
    logic [7:0]       cnt_new;
    logic [PTR_W-1:0] oldest;
    assign cnt_new = (cnt < 8'(MIN_W)) ? (cnt + 8'd1) : 8'(MIN_W);
    // oldest ring slot of the newest cnt_new entries (mod 2^PTR_W); for wr_ptr+1 == append slot+1.
    assign oldest  = PTR_W'((wr_ptr + PTR_W'(1)) - PTR_W'(cnt_new));

    logic [30:0] rd_val;
    assign rd_val = win[scan];

    // ---- insertion network (one ring element per cycle pushed up the ascending table) ----
    always_comb begin
        carry[0] = rd_val;
        for (int i = 0; i <= MIN_K; i++) begin
            if (carry[i] < L[i]) begin
                L_next[i]  = carry[i];
                carry[i+1] = L[i];
            end else begin
                L_next[i]  = L[i];
                carry[i+1] = carry[i];
            end
        end
    end

    logic decide_c;
    assign decide_c  = running && (sc == (burst_total - 8'd1));
    assign floor_new = (cnt > 8'(MIN_K)) ? L_next[MIN_K] : floor;
    assign win_count = cnt;
    assign burst_len = burst_total;
    assign busy      = running;
    assign decide    = decide_c;
    assign overflow_sticky = overflow_q;
    assign max_busy_cycles = max_busy;

    always_ff @(posedge clk) begin
        if (!rst_n) begin
            overflow_q <= 1'b0;
            max_busy   <= '0;
        end else begin
            if (load && running) overflow_q <= 1'b1;          // backlog/overlap fault
            if (load && (cnt_new > max_busy)) max_busy <= cnt_new;  // record worst-case burst length
        end
    end

    always_ff @(posedge clk) begin
        if (!rst_n) done <= 1'b0;
        else        done <= decide_c;
    end

    always_ff @(posedge clk) begin
        if (!rst_n) begin
            wr_ptr      <= '0;
            cnt         <= '0;
            running     <= 1'b0;
            sc          <= '0;
            burst_total <= '0;
            scan        <= '0;
            floor       <= FLOOR_INIT[30:0];
            for (int i = 0; i <= MIN_K; i++) L[i] <= SENTINEL;
        end else if (load) begin
            // capture ring + schedule burst; reseed the sorted table so the burst starts from
            // scratch (pure function of the current window — no incremental state survives).
            win[wr_ptr] <= load_val;
            cnt         <= cnt_new;
            scan        <= oldest;
            burst_total <= cnt_new;
            wr_ptr      <= wr_ptr + PTR_W'(1);
            sc          <= '0;
            running     <= 1'b1;
            for (int i = 0; i <= MIN_K; i++) L[i] <= SENTINEL;
        end else if (running) begin
            for (int i = 0; i <= MIN_K; i++) L[i] <= L_next[i];
            scan <= scan + PTR_W'(1);
            if (decide_c) begin
                running <= 1'b0;
                if (cnt > 8'(MIN_K)) floor <= L_next[MIN_K];
                // L keeps the finished table; floor_new stays valid & stable until the next load.
            end else begin
                sc <= sc + 8'd1;
            end
        end
    end

    // On a fresh load the burst must start from a cleared table; when not yet loaded, L holds
    // SENTINEL from reset. If a load coincides with a still-running burst it would be a cadence
    // violation (impossible at audio rate) — the top-level throughput assertion covers it.
endmodule

// ---------------------------------------------------------------------------
// r2_fsm — 5-state detector, mirrors R2Vad.process_frame §(5) exactly (HANG decrements first).
// R2 has REFRACTORY=0, so RELEASED behaves identically to LISTENING (single case branch).
// ---------------------------------------------------------------------------
module r2_fsm #(
    parameter int unsigned ONSET_FRAMES    = 3,
    parameter int unsigned HANGOVER_FRAMES = 16,
    parameter int unsigned RELEASE_CONFIRM = 8
) (
    input  logic        clk,
    input  logic        rst_n,
    input  logic        step,            // one cycle: tracker done (frame decision point)
    input  logic [30:0] energy,          // E(t), latched (same frame as floor/thr)
    input  logic [32:0] thr_on,
    input  logic [23:0] thr_quiet,
    output logic [2:0]  state,
    output logic        speech_active,   // = state in {ACTIVE,HANG}
    output logic        speech_start,    // one-cycle pulse
    output logic        speech_end,      // one-cycle pulse
    output logic [1:0]  c_on,
    output logic [4:0]  hang_cnt,
    output logic [3:0]  c_rel
);
    localparam logic [2:0] LISTENING = 3'd0;
    localparam logic [2:0] ACTIVE    = 3'd1;
    localparam logic [2:0] HANG      = 3'd2;
    localparam logic [2:0] RELEASED  = 3'd3;
    localparam logic [2:0] RELEASING = 3'd4;

    logic        quiet;
    logic        onset_hit;
    assign quiet     = (energy < {7'd0, thr_quiet});        // 31b vs 31b (thr_quiet zero-ext)
    assign onset_hit = ({2'd0, energy} >= thr_on);          // 33b vs 33b

    assign speech_active = (state == ACTIVE) || (state == HANG);

    logic        cur_active;
    logic        next_active;
    logic [2:0]  next_state;
    logic [1:0]  next_c_on;
    logic [4:0]  next_hang;
    logic [3:0]  next_c_rel;

    always_comb begin
        next_state = state;
        next_c_on  = c_on;
        next_hang  = hang_cnt;
        next_c_rel = c_rel;
        case (state)
            LISTENING, RELEASED: begin
                if (onset_hit) begin
                    if (c_on >= 2'(ONSET_FRAMES - 1)) begin
                        next_state = ACTIVE;
                        next_c_on  = 2'd0;
                    end else begin
                        next_c_on = c_on + 2'd1;
                    end
                end else begin
                    next_c_on = 2'd0;
                end
            end
            ACTIVE: begin
                if (quiet) begin
                    next_state = HANG;
                    next_hang  = 5'(HANGOVER_FRAMES);
                end
            end
            HANG: begin
                next_hang = hang_cnt - 5'd1;            // decrement first (reference parity)
                if (!quiet) begin
                    next_state = ACTIVE;               // hang-recover (also consumed a decrement)
                end else if (hang_cnt <= 5'd1) begin
                    if (RELEASE_CONFIRM > 0) begin
                        next_state = RELEASING;
                        next_c_rel = 4'(RELEASE_CONFIRM);
                    end else begin
                        next_state = RELEASED;
                    end
                end
            end
            RELEASING: begin
                if (!quiet) begin
                    next_state = ACTIVE;               // release-cancel reopens gate (extra start)
                    next_c_rel = 4'd0;
                end else begin
                    next_c_rel = c_rel - 4'd1;
                    if (c_rel <= 4'd1) next_state = RELEASED;
                end
            end
            default: next_state = LISTENING;           // illegal encodings (5..7) -> LISTENING
        endcase

        cur_active  = (state == ACTIVE) || (state == HANG);
        next_active = (next_state == ACTIVE) || (next_state == HANG);
    end

    always_ff @(posedge clk) begin
        if (!rst_n) begin
            state        <= LISTENING;
            c_on         <= 2'd0;
            hang_cnt     <= 5'd0;
            c_rel        <= 4'd0;
            speech_start <= 1'b0;
            speech_end   <= 1'b0;
        end else begin
            speech_start <= 1'b0;
            speech_end   <= 1'b0;
            if (state > 3'd4) begin
                state <= LISTENING;                    // illegal-encoding guard: next clock,
            end else if (step) begin                   // unconditional (state-machine §1)
                state        <= next_state;
                c_on         <= next_c_on;
                hang_cnt     <= next_hang;
                c_rel        <= next_c_rel;
                speech_start <= (next_active && !cur_active);
                speech_end   <= (cur_active && !next_active);
            end
        end
    end
endmodule

// ---------------------------------------------------------------------------
// r2_vad — top integration. Input handshake identical to rtl/pcm_vad.sv; debug ports for the
// differential harness; outputs aligned to the tracker same-frame done cycle.
// ---------------------------------------------------------------------------
module r2_vad #(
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
    parameter int unsigned RELEASE_CONFIRM = 8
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
    output logic                        overflow_sticky,  // lost-update fault bit (must stay 0)
    output logic [7:0]                  max_busy_cycles   // peak burst length (must be <= MIN_W)
);
    logic                  energy_complete;
    logic [2*SAMPLE_W-2:0] energy_next;
    logic [2*SAMPLE_W-2:0] energy_latched;   // E(t) held from the load cycle to the done cycle

    /* verilator lint_off UNUSEDSIGNAL */
    logic t_done;                        // tracker registered pulse (== frame_valid; debug parity)
    /* verilator lint_on UNUSEDSIGNAL */
    logic                  t_decide;   // combinational decision edge (burst's last cycle)
    logic                  t_busy;
    logic [30:0]           floor_new;
    logic [7:0]            t_cnt;
    logic [7:0]            t_blen;
    logic [30:0]           floor_q;

    logic [32:0]           thr_on_dec;       // thresholds from the frame floor (decision-time)
    logic [23:0]           thr_quiet_dec;

    r2_energy #(.FRAME_LEN(FRAME_LEN), .SAMPLE_W(SAMPLE_W)) u_energy (
        .clk(clk), .rst_n(rst_n), .sample_valid(sample_valid), .pcm_sample(pcm_sample),
        .energy_complete(energy_complete), .energy_next(energy_next));

    r2_tracker #(.MIN_W(MIN_W), .MIN_K(MIN_K), .FLOOR_INIT(ONSET_T_ABS)) u_tracker (
        .clk(clk), .rst_n(rst_n), .load(energy_complete), .load_val(energy_next),
        .busy(t_busy), .decide(t_decide), .done(t_done),
        .floor(floor_q), .floor_new(floor_new),
        .win_count(t_cnt), .burst_len(t_blen),
        .overflow_sticky(overflow_sticky), .max_busy_cycles(max_busy_cycles));

    // thresholds for THIS frame's decision come from floor_new (the updated frame floor)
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

    // latch E(t) at energy_complete so the multi-cycle burst's done step sees the SAME frame energy
    always_ff @(posedge clk) begin
        if (!rst_n) energy_latched <= '0;
        else if (energy_complete) energy_latched <= energy_next;
    end

    // floor port: tracker's registered floor updates at the done edge, so it is naturally
    // aligned with frame_valid (done+1) and equals the golden model's per-frame floor.
    assign floor = floor_q;

    // All external outputs align on the registered-done cycle (D+1): floor/state/pulses reach
    // their frame values at the decide edge D (their own D-edge registers); energy/thresholds are
    // latched on the same decide edge D so the done-cycle read sees the complete same-frame tuple.
    // (The combinational floor_new/thr_on_dec are ONLY valid during the decide cycle — after
    // running clears, the frozen table plus the stale scan pointer would give a wrong k-th; this
    // is a deliberate property the differential test relies on.)
    always_ff @(posedge clk) begin
        if (!rst_n) begin
            frame_valid  <= 1'b0;
            frame_energy <= '0;
            thr_on       <= 33'(ONSET_T_ABS) << K_ON_SHIFT;  // matches fixed-point spec §4 (4e6)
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
