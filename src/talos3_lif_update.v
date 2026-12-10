/*
 * Copyright (c) 2026 Ivan
 * SPDX-License-Identifier: Apache-2.0
 */
`default_nettype none

// Four-stage pipelined LIF arithmetic with registered retire outputs for clean SRAM write timing.
module talos3_lif_update (
    input wire clk,
    input wire capture_leak,
    input wire capture_base,
    input wire capture_total,
    input wire capture_retire,
    input wire signed [15:0] membrane,
    input wire signed [15:0] base_membrane,
    input wire signed [15:0] bias,
    input wire signed [17:0] recurrent_current,
    input wire [15:0] threshold,
    input wire [2:0] leak_shift,
    input wire [7:0] input_gain,
    input wire [1:0] input_code,
    input wire input_event,
    output reg fire,
    output reg signed [15:0] next_membrane
);
  wire signed [17:0] old_v = {{2{membrane[15]}}, membrane};
  wire signed [17:0] base_v = {{2{base_membrane[15]}}, base_membrane};
  wire [6:0] remainder_mask = (7'd1 << leak_shift) - 7'd1;
  wire round_up = !membrane[15] && |(membrane[6:0] & remainder_mask);

  reg signed [17:0] decay_floor, recurrent_bias;
  reg round_decay;
  reg signed [17:0] leaked_membrane, synaptic_drive, total;
  reg [15:0] threshold_retire;

  wire signed [17:0] drive = !input_event ? 18'sd0 :
                             (input_code == 2'd1) ? $signed({10'd0, input_gain}) :
                             (input_code == 2'd2) ? -$signed({10'd0, input_gain}) : 18'sd0;

  wire fire_comb = total >= $signed({2'd0, threshold_retire});
  wire signed [15:0] next_comb = fire_comb ? 16'sd0 :
                                 (total < -18'sd32768) ? -16'sd32768 :
                                 (total > 18'sd32767) ? 16'sd32767 : total[15:0];

  always @(posedge clk) begin
    if (capture_leak) begin
      decay_floor <= (leak_shift == 3'd0) ? 18'sd0 : ($signed(old_v) >>> leak_shift);
      round_decay <= round_up;
      recurrent_bias <= recurrent_current + $signed({{2{bias[15]}}, bias});
    end
    if (capture_base) begin
      leaked_membrane <= base_v - decay_floor;
      synaptic_drive <= recurrent_bias + drive - $signed({17'd0, round_decay});
    end
    if (capture_total) begin
      total <= leaked_membrane + synaptic_drive;
      threshold_retire <= threshold;
    end
    if (capture_retire) begin
      fire <= fire_comb;
      next_membrane <= next_comb;
    end
  end
endmodule

`default_nettype wire
