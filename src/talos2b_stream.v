/*
 * Copyright (c) 2026 Ivan
 * SPDX-License-Identifier: Apache-2.0
 */
`default_nettype none

// One SQI burst supplies the 64 packed records for each logical step.
module talos2b_stream #(
    parameter integer RAM_HALF_PERIOD = 1
) (
    input wire clk,
    input wire rst_n,
    input wire upload_valid,
    input wire [16:0] upload_addr,
    input wire [7:0] upload_data,
    output wire upload_ready,
    output reg upload_done,
    input wire load_model,
    input wire [16:0] model_base,
    output reg model_ready,
    output reg load_done,
    output reg [1:0] load_error,
    input wire start,
    input wire [15:0] events,
    output wire busy,
    output reg step_done,
    output reg [63:0] spikes,
    output wire ram_sck,
    output wire ram_cs_n,
    output wire [3:0] ram_qout,
    output wire [3:0] ram_qoe,
    input wire [3:0] ram_qin
);
  localparam [2:0] IDLE = 0, CLEAR = 1, REQUEST = 2, RECEIVE = 3, DRAIN = 4, UPLOAD = 5;
  localparam [16:0] LAST_MODEL_BASE = 17'h1fc40; // 128 KiB minus 960 bytes
  localparam [1:0] BAD_ADDRESS = 1, BAD_RECORD = 2;
  reg [2:0] state;
  reg [16:0] base;
  reg [5:0] neuron, retire_neuron;
  reg [3:0] byte_index;
  reg [15:0] frame;
  reg [55:0] params;
  reg [63:0] next_spikes;

  wire ram_ready, ram_done;
  wire [7:0] ram_data;
  wire select_requested = state == IDLE && load_model;
  wire step_accepted = state == IDLE && !load_model && start && model_ready;
  assign upload_ready = state == IDLE && !load_model && !step_accepted && ram_ready;
  wire upload_accepted = upload_valid && upload_ready;
  wire upload_overwrites_model = upload_addr >= base &&
                                 {1'b0, upload_addr} < {1'b0, base} + 18'd960;
  assign busy = state != IDLE;

  wire receive_byte = state == RECEIVE && ram_done;
  wire [55:0] next_params = {ram_data, params[55:8]};
  wire edge_byte = byte_index >= 7;
  wire last_edge = byte_index == 14;
  wire last_neuron = neuron == 63;
  wire bad_params = next_params[15] || next_params[15:0] == 0 || (&next_params[47:46]);
  wire bad_record = receive_byte && ((byte_index == 6 && bad_params) ||
                                     (edge_byte && (&ram_data[7:6])));
  wire finish_record = receive_byte && last_edge && !bad_record;

  sqi_ram #(.HALF_PERIOD(RAM_HALF_PERIOD)) external_memory (
      .clk(clk), .rst_n(rst_n), .cancel(bad_record),
      .req_valid(state == REQUEST || upload_accepted),
      .req_write(upload_accepted),
      .req_more(state == REQUEST && !(last_neuron && last_edge)),
      .req_addr(upload_accepted ? upload_addr : base),
      .req_data(upload_accepted ? upload_data : 8'd0),
      .req_ready(ram_ready), .done(ram_done), .read_data(ram_data),
      .ram_sck(ram_sck), .ram_cs_n(ram_cs_n),
      .sio_out(ram_qout), .sio_oe(ram_qoe), .sio_in(ram_qin)
  );

  reg signed [15:0] membranes [0:63];
  reg signed [15:0] old_membrane;
  reg [44:0] update_params;
  reg update_event;
  reg signed [10:0] current_sum;
  reg signed [7:0] edge_delta;
  reg edge_pending;
  reg [4:0] update_pipe;
  wire signed [7:0] gain = $signed({1'b0, params[38:32]});
  wire signed [17:0] current = {{7{current_sum[10]}}, current_sum};
  wire signed [15:0] updated;
  wire fire;
  wire retire = update_pipe[4];
  wire [63:0] completed_spikes = {fire, next_spikes[63:1]};

  // The next record arrives while the previous record drains through LIF.
  // Each edge uses one lookup and one signed add, spread over the gaps between bytes.
  lif_update lif (
      .clk(clk),
      .capture_leak(update_pipe[1]), .capture_base(update_pipe[2]),
      .capture_total(update_pipe[3]),
      .membrane(old_membrane), .base_membrane(old_membrane),
      .bias(update_params[31:16]), .recurrent_current(current),
      .threshold(update_params[15:0]), .leak_shift(update_params[34:32]),
      .input_gain(update_params[44:37]), .input_code(update_params[36:35]),
      .input_event(update_event), .fire(fire), .next_membrane(updated)
  );

  wire clear_membrane = state == CLEAR;
  wire write_membrane = retire;
  always @(posedge clk) begin
    if (clear_membrane || write_membrane)
      membranes[clear_membrane ? neuron : retire_neuron] <= clear_membrane ? 16'sd0 : updated;
    if (finish_record) begin
      old_membrane <= membranes[neuron];
      update_params <= {params[55:46], params[41:39], params[31:0]};
      retire_neuron <= neuron;
      update_event <= frame[params[45:42]];
    end
    if (receive_byte && !edge_byte) params <= next_params;
    if (receive_byte && edge_byte) begin
      if (!spikes[ram_data[5:0]]) edge_delta <= 0;
      else case (ram_data[7:6])
        2'd1: edge_delta <= gain;
        2'd2: edge_delta <= -gain;
        default: edge_delta <= 0;
      endcase
    end
    if (receive_byte && byte_index == 6) current_sum <= 0;
    else if (edge_pending) current_sum <= current_sum + {{3{edge_delta[7]}}, edge_delta};
  end

  always @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      state <= IDLE;
      base <= 0;
      neuron <= 0;
      byte_index <= 0;
      frame <= 0;
      edge_pending <= 0;
      update_pipe <= 0;
      next_spikes <= 0;
      spikes <= 0;
      model_ready <= 0;
      load_done <= 0;
      load_error <= 0;
      upload_done <= 0;
      step_done <= 0;
    end else begin
      load_done <= 0;
      upload_done <= 0;
      step_done <= 0;
      edge_pending <= receive_byte && edge_byte && !bad_record;
      update_pipe <= {update_pipe[3:0], finish_record};
      if (retire) next_spikes <= completed_spikes;
      case (state)
        IDLE: begin
          if (select_requested) begin
            if (model_base <= LAST_MODEL_BASE) begin
              base <= model_base;
              neuron <= 0;
              model_ready <= 0;
              spikes <= 0;
              load_error <= 0;
              state <= CLEAR;
            end else begin
              load_done <= 1;
              load_error <= BAD_ADDRESS;
            end
          end else if (step_accepted) begin
            frame <= events;
            neuron <= 0;
            byte_index <= 0;
            state <= REQUEST;
          end else if (upload_accepted) begin
            if (upload_overwrites_model) model_ready <= 0;
            state <= UPLOAD;
          end
        end
        CLEAR: begin
          neuron <= neuron + 1'b1;
          if (last_neuron) begin
            model_ready <= 1;
            load_done <= 1;
            state <= IDLE;
          end
        end
        REQUEST: if (ram_ready) state <= RECEIVE;
        RECEIVE: if (ram_done) begin
          if (bad_record) begin
            // A partially updated membrane bank must be cleared by reselecting
            // the model. Retain the last complete spike vector for diagnostics.
            model_ready <= 0;
            load_error <= BAD_RECORD;
            step_done <= 1;
            state <= IDLE;
          end else if (last_edge) begin
            byte_index <= 0;
            neuron <= neuron + 1'b1;
            state <= last_neuron ? DRAIN : REQUEST;
          end else begin
            byte_index <= byte_index + 1'b1;
            state <= REQUEST;
          end
        end
        DRAIN: if (retire) begin
          spikes <= completed_spikes;
          step_done <= 1;
          state <= IDLE;
        end
        UPLOAD: if (ram_done) begin
          upload_done <= 1;
          state <= IDLE;
        end
        default: state <= IDLE;
      endcase
    end
  end
endmodule

`default_nettype wire
