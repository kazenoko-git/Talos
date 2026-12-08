/*
 * Copyright (c) 2026 Ivan
 * SPDX-License-Identifier: Apache-2.0
 */
`default_nettype none

// Standalone 64-neuron step engine. LANES must be 1, 2, or 4.
// Neuron i maps to lane i % LANES, row i / LANES.
module talos2b_step_core #(
    parameter integer LANES = 2,
    parameter CHECK_LOADED = 1'b1,
    localparam integer LANE_BITS = $clog2(LANES),
    localparam integer ROW_BITS = 6 - LANE_BITS
) (
    input wire clk,
    input wire rst_n,
    input wire invalidate_model,
    input wire load,
    input wire [5:0] load_neuron,
    input wire [127:0] load_config,
    input wire signed [15:0] load_membrane,
    output wire load_rejected,
    input wire [ROW_BITS-1:0] inspect_row,
    output wire [LANES*16-1:0] inspect_membranes,
    input wire start,
    input wire [15:0] events,
    output reg busy,
    output reg done,
    output reg [63:0] spikes
);
  localparam integer ROWS = 64 / LANES;
  localparam [ROW_BITS-1:0] LAST_ROW = {ROW_BITS{1'b1}};
  localparam integer PIPE_STAGES = 6;

  reg [63:0] next_spikes;
  wire all_loaded;
  reg [15:0] frame;
  reg [ROW_BITS-1:0] read_row;
  reg reading;
  reg [PIPE_STAGES-1:0] valid;
  reg [ROW_BITS-1:0] row_pipe [0:PIPE_STAGES-1];
  wire [LANES-1:0] firing;
  wire write_result = valid[PIPE_STAGES-1];
  wire [ROW_BITS-1:0] result_row = row_pipe[PIPE_STAGES-1];
  wire [ROW_BITS-1:0] bank_read_row = busy ? read_row : inspect_row;
  wire load_row = load && !busy;
  localparam integer LANE_INDEX_WIDTH = LANES == 1 ? 1 : LANE_BITS;
  wire [LANE_INDEX_WIDTH-1:0] load_lane = LANES == 1 ? 1'b0 : load_neuron[LANE_INDEX_WIDTH-1:0];
  wire [ROW_BITS-1:0] load_address = load_neuron[5:LANE_BITS];

  // Low 64 bits are the original eight parameter bytes. High 64 are
  // the original eight edge bytes. Byte zero is in the least significant bits.
  wire [7:0] bad_edge;
  wire [119:0] compact_config = {load_config[127:56], load_config[53:48],
                                  load_config[42:40], load_config[38:32], load_config[31:0]};
  wire bad_parameters = load_config[15] || load_config[15:0] == 0 ||
                        load_config[39] || (|load_config[47:43]) ||
                        (|load_config[55:54]) || (&load_config[53:52]);
  `ifdef TALOS2B_COMPACT_MODEL
  wire bad_compact_row = LANES == 1 &&
      ((|load_config[15:8]) || load_config[31:24] != {8{load_config[23]}} ||
       (|load_config[38:36]) || (|load_config[63:59]) ||
       (|{load_config[127:126], load_config[119:118],
          load_config[111:110], load_config[103:102]}));
  `else
  wire bad_compact_row = 1'b0;
  `endif
  assign load_rejected = load_row && (bad_parameters || (|bad_edge) || bad_compact_row);

  for (genvar edge_index = 0; edge_index < 8; edge_index = edge_index + 1) begin : check_edge
    assign bad_edge[edge_index] = &load_config[70+8*edge_index+:2];
  end

  // The standalone interface accepts individual rows in any order. An
  // integration that qualifies START after a complete image can omit this map.
  if (CHECK_LOADED) begin : track_loaded
    reg [63:0] loaded;
    always @(posedge clk or negedge rst_n) begin
      if (!rst_n) loaded <= 0;
      else if (!busy && invalidate_model) loaded <= 0;
      else if (load_row) loaded[load_neuron] <= !load_rejected;
    end
    assign all_loaded = &loaded;
  end else begin : trust_start
    assign all_loaded = 1'b1;
  end

  integer stage;
  // Rows retire in order. Shift each group in and publish after the final row.
  wire [63:0] completed_spikes = {firing, next_spikes[63:LANES]};

  always @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      next_spikes <= 0;
      spikes <= 0;
      frame <= 0;
      read_row <= 0;
      reading <= 0;
      valid <= 0;
      busy <= 0;
      done <= 0;
    end else begin
      done <= 0;
      if (!busy && invalidate_model) begin
        next_spikes <= 0;
        spikes <= 0;
      end else if (!busy && !load_row && start && all_loaded) begin
        frame <= events;
        read_row <= 0;
        reading <= 1;
        busy <= 1;
      end
      if (busy) begin
        valid <= {valid[PIPE_STAGES-2:0], reading};
        row_pipe[0] <= read_row;
        for (stage = 1; stage < PIPE_STAGES; stage = stage + 1)
          row_pipe[stage] <= row_pipe[stage-1];
        if (reading) begin
          read_row <= read_row + 1'b1;
          if (read_row == LAST_ROW) reading <= 0;
        end
        if (write_result) begin
          next_spikes <= completed_spikes;
          if (result_row == LAST_ROW) begin
            spikes <= completed_spikes;
            done <= 1;
            busy <= 0;
          end
        end
      end
    end
  end

  for (genvar lane = 0; lane < LANES; lane = lane + 1) begin : bank
    talos2b_step_lane #(.ROWS(ROWS)) datapath (
        .clk(clk),
        .read_enable(rst_n && (!busy || reading)),
        .read_row(bank_read_row),
        .load_enable(rst_n && load_row && !invalidate_model &&
                     !load_rejected && load_lane == LANE_INDEX_WIDTH'(lane)),
        .load_row(load_address),
        .load_config(compact_config),
        .load_membrane(load_membrane),
        .previous_spikes(spikes),
        .frame(frame),
        .valid(valid[4:0]),
        .write_result(rst_n && write_result),
        .result_row(result_row),
        .fire(firing[lane]),
        .inspect_membrane(inspect_membranes[lane*16+:16])
    );
  end
endmodule

module talos2b_step_lane #(
    parameter integer ROWS = 32,
    localparam integer ROW_BITS = $clog2(ROWS)
) (
    input wire clk,
    input wire read_enable,
    input wire [ROW_BITS-1:0] read_row,
    input wire load_enable,
    input wire [ROW_BITS-1:0] load_row,
    input wire [119:0] load_config,
    input wire signed [15:0] load_membrane,
    input wire [63:0] previous_spikes,
    input wire [15:0] frame,
    input wire [4:0] valid,
    input wire write_result,
    input wire [ROW_BITS-1:0] result_row,
    output wire fire,
    output wire signed [15:0] inspect_membrane
);
  wire [119:0] config_q;
  wire signed [15:0] membrane_q;
  wire signed [15:0] updated;
  wire membrane_write = load_enable || write_result;
  wire [ROW_BITS-1:0] membrane_address = load_enable ? load_row : result_row;

  // Configuration reads belong to steps and configuration writes to idle.
  // Membranes have independent read/write addresses so updates can retire
  // while a later row enters the pipeline.
  talos2b_config_bank #(.ROWS(ROWS)) configuration (
      .clk(clk),
      .enable(load_enable || read_enable),
      .write_enable(load_enable),
      .address(load_enable ? load_row : read_row),
      .data_in(load_config),
      .data_out(config_q)
  );
  talos2b_membrane_bank #(.ROWS(ROWS)) membranes (
      .clk(clk),
      .write_enable(membrane_write),
      .write_address(membrane_address),
      .data_in(load_enable ? load_membrane : updated),
      .read_enable(read_enable),
      .read_address(read_row),
      .data_out(membrane_q)
  );
  assign inspect_membrane = membrane_q;

  // The single lane writes state only when a valid row retires. Its pipeline
  // can clock through bubbles without per-register feedback muxes.
  localparam FREE_RUNNING_PIPELINE = ROWS == 64;
  // All eight edges share one gain. Reduce their active signs first.
  reg signed [1:0] edge_sign [0:7];
  for (genvar slot = 0; slot < 8; slot = slot + 1) begin : edge_terms
    wire [7:0] slot_data = config_q[56+8*slot+:8];
    always @(posedge clk) begin
      if (FREE_RUNNING_PIPELINE || valid[0]) begin
        if (!previous_spikes[slot_data[5:0]]) edge_sign[slot] <= 0;
        else case (slot_data[7:6])
          2'd1: edge_sign[slot] <= 2'sd1;
          2'd2: edge_sign[slot] <= -2'sd1;
          default: edge_sign[slot] <= 0;
        endcase
      end
    end
  end

  wire signed [2:0] pair_01 = edge_sign[0] + edge_sign[1];
  wire signed [2:0] pair_23 = edge_sign[2] + edge_sign[3];
  wire signed [2:0] pair_45 = edge_sign[4] + edge_sign[5];
  wire signed [2:0] pair_67 = edge_sign[6] + edge_sign[7];
  reg signed [3:0] edges_low, edges_high;
  reg [6:0] gain_select, gain_sum;
  wire signed [4:0] net_edges = edges_low + edges_high;
  // ±8 edges at gain 127 fit in a signed 11-bit current.
  wire signed [10:0] recurrent_sum = net_edges * $signed({1'b0, gain_sum});
  wire signed [17:0] recurrent_current = {{7{recurrent_sum[10]}}, recurrent_sum};

  // Carry the matching parameters and state alongside the recurrent reduction
  // and through the stages of the existing LIF pipeline.
  reg [44:0] params_select, params_sum;
  reg signed [15:0] membrane_select, membrane_sum, membrane_base;
  reg [9:0] input_base;
  reg [15:0] threshold_base, threshold_total, threshold_result;
  reg event_select, event_sum, event_base;
  always @(posedge clk) begin
    if (FREE_RUNNING_PIPELINE || valid[0]) begin
      gain_select <= config_q[38:32];
      params_select <= {config_q[55:46], config_q[41:39], config_q[31:0]};
      membrane_select <= membrane_q;
      event_select <= frame[config_q[45:42]];
    end
    if (FREE_RUNNING_PIPELINE || valid[1]) begin
      edges_low <= pair_01 + pair_23;
      edges_high <= pair_45 + pair_67;
      gain_sum <= gain_select;
      params_sum <= params_select;
      membrane_sum <= membrane_select;
      event_sum <= event_select;
    end
    if (FREE_RUNNING_PIPELINE || valid[2]) begin
      membrane_base <= membrane_sum;
      input_base <= params_sum[44:35];
      event_base <= event_sum;
      threshold_base <= params_sum[15:0];
    end
    if (FREE_RUNNING_PIPELINE || valid[3]) threshold_total <= threshold_base;
    if (FREE_RUNNING_PIPELINE || valid[4]) threshold_result <= threshold_total;
  end

  lif_update lif (
      .clk(clk),
      .capture_leak(FREE_RUNNING_PIPELINE || valid[2]),
      .capture_base(FREE_RUNNING_PIPELINE || valid[3]),
      .capture_total(FREE_RUNNING_PIPELINE || valid[4]),
      .membrane(membrane_sum),
      .base_membrane(membrane_base),
      .bias(params_sum[31:16]),
      .recurrent_current(recurrent_current),
      .threshold(threshold_result),
      .leak_shift(params_sum[34:32]),
      .input_gain(input_base[9:2]),
      .input_code(input_base[1:0]),
      .input_event(event_base),
      .fire(fire),
      .next_membrane(updated)
  );
endmodule

// Logical single-port synchronous bank. One 120-bit word per lane and
// cycle is the interface a physical SRAM implementation must supply.
module talos2b_config_bank #(
    parameter integer ROWS = 32,
    localparam integer ROW_BITS = $clog2(ROWS)
) (
    input wire clk,
    input wire enable,
    input wire write_enable,
    input wire [ROW_BITS-1:0] address,
    input wire [119:0] data_in,
    output wire [119:0] data_out
);
  `ifdef TALOS2B_IHP_SRAM
  if (ROWS == 64) begin : ihp
    talos2b_ihp_config_bank bank (
        .clk(clk), .enable(enable), .write_enable(write_enable),
        .address(address), .data_in(data_in), .data_out(data_out)
    );
  end else
  `endif
  if (1) begin : inferred
    reg [119:0] read_data;
    reg [119:0] words [0:ROWS-1];
    assign data_out = read_data;
    always @(posedge clk) begin
      if (enable) begin
        if (write_enable) words[address] <= data_in;
        else read_data <= words[address];
      end
    end
  end
endmodule

// A separate read and write port lets one state update retire per cycle.
module talos2b_membrane_bank #(
    parameter integer ROWS = 32,
    localparam integer ROW_BITS = $clog2(ROWS)
) (
    input wire clk,
    input wire write_enable,
    input wire [ROW_BITS-1:0] write_address,
    input wire [15:0] data_in,
    input wire read_enable,
    input wire [ROW_BITS-1:0] read_address,
    output wire [15:0] data_out
);
  `ifdef TALOS2B_IHP_SRAM
  if (ROWS == 64) begin : ihp
    talos2b_ihp_membrane_bank bank (
        .clk(clk), .write_enable(write_enable), .write_address(write_address),
        .data_in(data_in), .read_enable(read_enable), .read_address(read_address),
        .data_out(data_out)
    );
  end else
  `endif
  if (1) begin : inferred
    reg [15:0] read_data;
    reg [15:0] words [0:ROWS-1];
    assign data_out = read_data;
    always @(posedge clk) begin
      if (write_enable) words[write_address] <= data_in;
      if (read_enable) read_data <= words[read_address];
    end
  end
endmodule

`default_nettype wire
