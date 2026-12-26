// Phase 10B.10 formal harness for r2_vad (yosys-smtbmc + z3, bounded).
// Pattern: formal/vad_formal.sv (closed system, explicit `initial` values, shrunk parameters so
// frames, bursts, warm-up and the release chain are reachable within the depth budget).
// Shrunk: FRAME_LEN=4, MIN_W=3, MIN_K=1, ONSET=2, HANG=2, RC=2.
//   MIN_W=3 < FRAME_LEN=4 keeps burst (<=3 cyc) strictly inside the frame interval so the
//   zero-margin overlap case (burst decision cycle == next load) never arises; overflow_sticky
//   asserts it empirically on this model too.
// Threshold constants stay at the frozen R2 values. Energy values are constrained so
// floor <= 3_500_000 (see A-floor) to keep the P8 reconstruction bit-accurate at 32-bit width.
`timescale 1ns/1ps
`default_nettype none
module r2_formal (input logic clk);
    localparam int unsigned FL = 4;
    localparam int unsigned MW = 3;
    localparam int unsigned MK = 1;

    logic rst_n;
    logic sample_valid;
    logic signed [15:0] pcm_sample;
    wire frame_valid;
    wire [30:0] frame_energy;
    wire speech_active, speech_start, speech_end;
    wire [30:0] floor;
    wire [32:0] thr_on;
    wire [23:0] thr_quiet;
    wire [2:0] state;
    wire [1:0] c_on;
    wire [4:0] hang_cnt;
    wire [3:0] c_rel;
    wire       tracker_busy;
    wire [7:0] win_count;
    wire       overflow_sticky;
    wire [7:0] max_busy_cycles;

    r2_vad #(
        .FRAME_LEN(FL), .SAMPLE_W(16), .ONSET_T_ABS(1_000_000), .SUS_T_ABS(250_000),
        .SUS_T_MAX(16_000_000), .K_ON_SHIFT(2), .K_SUS_SHIFT(1),
        .MIN_W(MW), .MIN_K(MK), .ONSET_FRAMES(2), .HANGOVER_FRAMES(2), .RELEASE_CONFIRM(2)
    ) u (
        .clk(clk), .rst_n(rst_n), .sample_valid(sample_valid), .pcm_sample(pcm_sample),
        .frame_valid(frame_valid), .frame_energy(frame_energy),
        .speech_active(speech_active), .speech_start(speech_start), .speech_end(speech_end),
        .floor(floor), .thr_on(thr_on), .thr_quiet(thr_quiet), .state(state),
        .c_on(c_on), .hang_cnt(hang_cnt), .c_rel(c_rel),
        .tracker_busy(tracker_busy), .win_count(win_count), .burst_len(),
        .overflow_sticky(overflow_sticky), .max_busy_cycles(max_busy_cycles)
    );

    reg p_reset, p_start, p_end, past_valid, past_valid2, p_win_valid;
    reg [2:0] state_q;
    reg [7:0] win_q;

    initial begin
        rst_n        = 1'b0;
        p_reset      = 1'b0;
        p_start      = 1'b0;
        p_end        = 1'b0;
        past_valid   = 1'b0;
        past_valid2  = 1'b0;
        p_win_valid  = 1'b0;
        state_q      = 3'd0;
        win_q        = 8'd0;
    end

    always @(posedge clk) begin
        rst_n       <= 1'b1;
        past_valid  <= 1'b1;
        past_valid2 <= past_valid;
        p_reset     <= !rst_n;
        p_start     <= speech_start;
        p_end       <= speech_end;
        state_q     <= state;
        win_q       <= win_count;
        p_win_valid <= 1'b1;
    end

    localparam logic [2:0] S_LISTEN = 3'd0, S_ACTIVE = 3'd1, S_HANG = 3'd2,
                           S_RELEASED = 3'd3, S_RELEASING = 3'd4;

    always @(posedge clk) begin
        if (past_valid) begin
            if (p_reset) begin
                assert (!speech_active);
                assert (!speech_start && !speech_end);
            end
            // P1: start/end mutually exclusive
            assert (!(speech_start && speech_end));
            // P4: illegal state encodings unreachable
            assert (state <= 3'd4);
            // P5: active == state in {ACTIVE, HANG}
            assert (speech_active == ((state == S_ACTIVE) || (state == S_HANG)));
            // P6: counter bounds (shrunk loads: ONSET-1=1, HANG=2, RC=2)
            assert (c_on <= 2'd1);
            assert (hang_cnt <= 5'd2);
            assert (c_rel <= 4'd2);
            // P7: window count <= W, warm-up monotone (+0/+1 per cycle)
            if (p_win_valid) assert (win_count <= MW[7:0]);
            // monotonicity needs win_q to be reset-clean: at step 1 win_q captured the still-free
            // step-0 DUT state (reset applies ON the first edge), hence the past_valid2 gate
            // (same reason vad_formal gates prev-cycle comparisons this way).
            if (past_valid2) assert (!(win_count < win_q));
            // throughput safety on the formal model: burst fits the frame interval, no backlog
            assert (max_busy_cycles <= MW[7:0]);
            assert (!overflow_sticky);
            if (past_valid2) begin
                // P2: pulses single-cycle
                assert (!(speech_start && p_start));
                assert (!(speech_end && p_end));
                // P3: state changes only along legal edges of the transition table
                case ({state_q, state})
                    {S_LISTEN, S_LISTEN}, {S_ACTIVE, S_ACTIVE}, {S_HANG, S_HANG},
                    {S_RELEASED, S_RELEASED}, {S_RELEASING, S_RELEASING},
                    {S_LISTEN, S_ACTIVE}, {S_RELEASED, S_ACTIVE},
                    {S_ACTIVE, S_HANG},
                    {S_HANG, S_ACTIVE}, {S_HANG, S_RELEASING},
                    {S_RELEASING, S_ACTIVE}, {S_RELEASING, S_RELEASED}: ;
                    default: assert (state == S_LISTEN &&
                                     (state_q == 3'd5 || state_q == 3'd6 || state_q == 3'd7));
                endcase
            end
            // P8: threshold invariants + exact reconstruction from the REGISTERED floor.
            // (floor and thr_* are latched from the same decision-edge datapath, so the pair is
            //  self-consistent; floor<=FLOOR_MAX keeps this at full 32-bit comparison width.)
            assert (thr_on >= 33'd1_000_000);
            assert (thr_quiet >= 24'd250_000 && thr_quiet <= 24'd16_000_000);
            assert (thr_on == ((33'(floor) << 2) > 33'd1_000_000 ? (33'(floor) << 2)
                                                                 : 33'd1_000_000));
            assert (33'(thr_quiet) == ((33'(floor) << 1) < 33'd250_000 ? 33'd250_000
                              : ((33'(floor) << 1) > 33'd16_000_000 ? 33'd16_000_000
                              : (33'(floor) << 1))));
        end
    end
endmodule
`default_nettype wire
