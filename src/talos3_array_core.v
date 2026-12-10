/*
 * Copyright (c) 2026 Ivan
 * SPDX-License-Identifier: Apache-2.0
 */
`default_nettype none

// Four-bank 256-neuron parallel LIF core with programmable cross-bank routing.
module talos3_array_core (
    input wire clk,
    input wire rst_n,
    input wire invalidate_model,
    input wire load,
    input wire [7:0] load_neuron,
    input wire [63:0] load_config,
    input wire signed [15:0] load_membrane,
    output wire load_rejected,
    input wire xbar_write,
    input wire [5:0] xbar_addr,
    input wire [5:0] xbar_wdata,
    output wire [5:0] xbar_rdata,
    input wire [5:0] last_row,
    input wire [7:0] inspect_neuron,
    output wire signed [15:0] inspect_membrane,
    input wire start,
    input wire [15:0] events,
    output reg busy,
    output reg done,
    output reg [255:0] spikes
);
  localparam integer PIPE_STAGES = 8;

  reg [255:0] next_spikes;
  reg [15:0] frame;
  reg [5:0] read_row;
  reg [5:0] active_last_row;
  reg reading;
  reg [PIPE_STAGES-1:0] valid;
  reg [5:0] row_pipe [0:PIPE_STAGES-1];

  // 64 programmable cross-bank import taps: 4 banks x 16 slots [48..63].
  // Slots 48+4*t..48+4*t+3 select any neuron 0..63 from source bank t (0..3).
  reg [5:0] xbar_sel [0:63];
  assign xbar_rdata = xbar_sel[xbar_addr];

  wire write_result = valid[PIPE_STAGES-1];
  wire [5:0] result_row = row_pipe[PIPE_STAGES-1];
  wire [5:0] bank_read_row = busy ? read_row : inspect_neuron[5:0];
  wire load_row = load && !busy;
  wire [1:0] load_bank = load_neuron[7:6];
  wire [5:0] load_addr = load_neuron[5:0];

  wire [3:0] bad_edge;
  for (genvar e = 0; e < 4; e = e + 1) begin : check_edge
    assign bad_edge[e] = &load_config[32+8*e+6+:2];
  end
  wire bad_params = (load_config[7:0] == 8'd0) || (&load_config[28:27]);
  assign load_rejected = load_row && (bad_params || (|bad_edge));

  wire [3:0] firing;
  wire signed [15:0] bank_inspect [0:3];
  assign inspect_membrane = bank_inspect[inspect_neuron[7:6]];

  reg [255:0] completed_spikes;
  always @* begin
    completed_spikes = next_spikes;
    completed_spikes[{2'd0, result_row}] = firing[0];
    completed_spikes[{2'd1, result_row}] = firing[1];
    completed_spikes[{2'd2, result_row}] = firing[2];
    completed_spikes[{2'd3, result_row}] = firing[3];
  end

  integer idx, stage;
  always @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      next_spikes <= 256'd0;
      spikes <= 256'd0;
      frame <= 16'd0;
      read_row <= 6'd0;
      active_last_row <= 6'd63;
      reading <= 1'b0;
      valid <= {PIPE_STAGES{1'b0}};
      for (stage = 0; stage < PIPE_STAGES; stage = stage + 1) row_pipe[stage] <= 6'd0;
      busy <= 1'b0;
      done <= 1'b0;
      // Default cross-bank identity: each slot 48..63 stays local inside its bank.
      for (idx = 0; idx < 64; idx = idx + 1) begin
        xbar_sel[idx] <= {2'b11, idx[3:0]};
      end
    end else begin
      done <= 1'b0;
      if (xbar_write && !busy) begin
        xbar_sel[xbar_addr] <= xbar_wdata;
      end
      if (!busy && invalidate_model) begin
        next_spikes <= 256'd0;
        spikes <= 256'd0;
      end else if (!busy && !load_row && start) begin
        frame <= events;
        read_row <= 6'd0;
        active_last_row <= last_row;
        reading <= 1'b1;
        busy <= 1'b1;
        valid <= {PIPE_STAGES{1'b0}};
      end
      if (busy) begin
        valid <= {valid[PIPE_STAGES-2:0], reading};
        row_pipe[0] <= read_row;
        for (stage = 1; stage < PIPE_STAGES; stage = stage + 1) begin
          row_pipe[stage] <= row_pipe[stage-1];
        end
        if (reading) begin
          if (read_row == active_last_row) reading <= 1'b0;
          else read_row <= read_row + 1'b1;
        end
        if (write_result) begin
          next_spikes <= completed_spikes;
          if (result_row == active_last_row) begin
            spikes <= completed_spikes;
            done <= 1'b1;
            busy <= 1'b0;
          end
        end
      end
    end
  end

  for (genvar b = 0; b < 4; b = b + 1) begin : bank
    wire [15:0] xbar_view;
    for (genvar t = 0; t < 4; t = t + 1) begin : src_bank
      wire [63:0] src_spikes = spikes[64*t+:64];
      for (genvar k = 0; k < 4; k = k + 1) begin : tap
        assign xbar_view[4*t+k] = src_spikes[xbar_sel[16*b+4*t+k]];
      end
    end
    wire [63:0] bank_spike_view = {xbar_view, spikes[64*b+:48]};

    talos3_bank_lane datapath (
        .clk(clk),
        .read_enable(rst_n && (!busy || reading)),
        .read_row(bank_read_row),
        .load_enable(rst_n && load_row && !invalidate_model &&
                     !load_rejected && (load_bank == b[1:0])),
        .load_row(load_addr),
        .load_config(load_config),
        .load_membrane(load_membrane),
        .spike_view(bank_spike_view),
        .frame(frame),
        .write_result(rst_n && write_result),
        .result_row(result_row),
        .fire(firing[b]),
        .inspect_membrane(bank_inspect[b])
    );
  end
endmodule

`default_nettype wire
