/*
 * Copyright (c) 2026 Ivan
 * SPDX-License-Identifier: Apache-2.0
 */
`default_nettype none

// Single 64-neuron LIF bank backed by 64x64 config and 64x22 membrane SRAMs.
module talos3_bank_lane (
    input wire clk,
    input wire read_enable,
    input wire [5:0] read_row,
    input wire load_enable,
    input wire [5:0] load_row,
    input wire [63:0] load_config,
    input wire signed [15:0] load_membrane,
    input wire [63:0] spike_view,
    input wire [15:0] frame,
    input wire write_result,
    input wire [5:0] result_row,
    output wire fire,
    output wire signed [15:0] inspect_membrane
);
  wire [63:0] config_q;
  wire signed [15:0] membrane_q;
  wire signed [15:0] updated;
  wire membrane_write = load_enable || write_result;
  wire [5:0] membrane_address = load_enable ? load_row : result_row;

  talos3_config_bank configuration (
      .clk(clk),
      .enable(load_enable || read_enable),
      .write_enable(load_enable),
      .address(load_enable ? load_row : read_row),
      .data_in(load_config),
      .data_out(config_q)
  );

  talos3_membrane_bank membranes (
      .clk(clk),
      .write_enable(membrane_write),
      .write_address(membrane_address),
      .data_in(load_enable ? load_membrane : updated),
      .read_enable(read_enable),
      .read_address(read_row),
      .data_out(membrane_q)
  );
  assign inspect_membrane = membrane_q;

  // Stage 1: register SRAM outputs for single-cycle read timing closure.
  reg [63:0] config_r;
  reg signed [15:0] membrane_r;
  always @(posedge clk) begin
    config_r <= config_q;
    membrane_r <= membrane_q;
  end

  // Stage 2: decode 4 ternary recurrent slots and external event bit.
  reg signed [1:0] edge_sign [0:3];
  for (genvar slot = 0; slot < 4; slot = slot + 1) begin : edge_terms
    wire [7:0] slot_data = config_r[32+8*slot+:8];
    always @(posedge clk) begin
      if (!spike_view[slot_data[5:0]]) edge_sign[slot] <= 2'sd0;
      else case (slot_data[7:6])
        2'd1: edge_sign[slot] <= 2'sd1;
        2'd2: edge_sign[slot] <= -2'sd1;
        default: edge_sign[slot] <= 2'sd0;
      endcase
    end
  end

  // Channel [26:23] is decoded in stage 2, so pack only surviving 28 parameter bits.
  reg [22:0] params_low_select, params_low_sum;
  reg [4:0] params_in_select, params_in_sum;
  reg signed [15:0] membrane_select, membrane_sum, membrane_base;
  reg [4:0] input_base;
  reg [7:0] threshold_base, threshold_total;
  reg event_select, event_sum, event_base;

  // Stage 3: pairwise sum of 4 ternary edges -> signed range [-4..+4].
  wire signed [2:0] pair_01 = edge_sign[0] + edge_sign[1];
  wire signed [2:0] pair_23 = edge_sign[2] + edge_sign[3];
  reg signed [3:0] edges_sum;
  wire signed [8:0] recurrent_prod = edges_sum * $signed({1'b0, params_low_sum[19:16]});
  wire signed [17:0] recurrent_current = {{9{recurrent_prod[8]}}, recurrent_prod};

  always @(posedge clk) begin
    params_low_select <= config_r[22:0];
    params_in_select <= config_r[31:27];
    membrane_select <= membrane_r;
    event_select <= frame[config_r[26:23]];

    edges_sum <= pair_01 + pair_23;
    params_low_sum <= params_low_select;
    params_in_sum <= params_in_select;
    membrane_sum <= membrane_select;
    event_sum <= event_select;

    membrane_base <= membrane_sum;
    input_base <= params_in_sum;
    event_base <= event_sum;
    threshold_base <= params_low_sum[7:0];

    threshold_total <= threshold_base;
  end

  talos3_lif_update lif (
      .clk(clk),
      .capture_leak(1'b1),
      .capture_base(1'b1),
      .capture_total(1'b1),
      .capture_retire(1'b1),
      .membrane(membrane_sum),
      .base_membrane(membrane_base),
      .bias({{8{params_low_sum[15]}}, params_low_sum[15:8]}),
      .recurrent_current(recurrent_current),
      .threshold({8'd0, threshold_total}),
      .leak_shift(params_low_sum[22:20]),
      .input_gain({5'd0, input_base[4:2]}),
      .input_code(input_base[1:0]),
      .input_event(event_base),
      .fire(fire),
      .next_membrane(updated)
  );
endmodule

`default_nettype wire
