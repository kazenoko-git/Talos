/*
 * Copyright (c) 2026 Ivan
 * SPDX-License-Identifier: Apache-2.0
 */
`default_nettype none

// Synchronous command interface for a resident 64x8 model and its SQI store.
module talos2b_load_once #(
    parameter integer LANES = 2,
    parameter integer RAM_HALF_PERIOD = 2,
    localparam integer ROW_BITS = 6 - $clog2(LANES)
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
    output wire step_done,
    output wire [63:0] spikes,
    input wire [ROW_BITS-1:0] inspect_row,
    output wire [LANES*16-1:0] inspect_membranes,
    output wire ram_sck,
    output wire ram_cs_n,
    output wire [3:0] ram_qout,
    output wire [3:0] ram_qoe,
    input wire [3:0] ram_qin
);
  localparam [2:0] IDLE = 0, REQUEST = 1, RECEIVE = 2, COMMIT = 3, UPLOADING = 4;
  localparam [16:0] PARAM_BASE = 512, STATE_BASE = 1024;
  localparam [16:0] LAST_MODEL_BASE = 17'h1fb80; // 128 KiB minus 1,152 bytes
  localparam [1:0] BAD_ADDRESS = 1, BAD_RECORD = 2;

  reg [2:0] state;
  reg [16:0] base, read_addr;
  reg [5:0] neuron;
  reg [4:0] byte_index;
  wire [143:0] record;
  wire step_busy, load_rejected;
  wire ram_ready, ram_done;
  wire [7:0] ram_data;

  wire free_port = state == IDLE && !step_busy;
  wire load_requested = free_port && load_model;
  wire load_accepted = load_requested && model_base <= LAST_MODEL_BASE;
  wire step_accepted = free_port && !load_model && model_ready && start;
  assign upload_ready = free_port && !load_model && !step_accepted && ram_ready;
  wire upload_accepted = upload_valid && upload_ready;
  assign busy = !free_port;

  // Read each record as three bursts in the existing SNN-0x21 image.
  // The shift register receives params, edges, then the initial membrane.
  wire burst_end = byte_index == 7 || byte_index == 15 || byte_index == 17;
  wire [16:0] graph_offset = {8'd0, neuron, 3'b000};
  wire [16:0] membrane_offset = {10'd0, neuron, 1'b0};

  sqi_ram #(.HALF_PERIOD(RAM_HALF_PERIOD)) external_memory (
      .clk(clk),
      .rst_n(rst_n),
      .cancel(1'b0),
      .req_valid(state == REQUEST || upload_accepted),
      .req_write(upload_accepted),
      .req_more(state == REQUEST && !burst_end),
      .req_addr(upload_accepted ? upload_addr : read_addr),
      .req_data(upload_accepted ? upload_data : 8'd0),
      .req_ready(ram_ready),
      .done(ram_done),
      .read_data(ram_data),
      .ram_sck(ram_sck),
      .ram_cs_n(ram_cs_n),
      .sio_out(ram_qout),
      .sio_oe(ram_qoe),
      .sio_in(ram_qin)
  );

  talos2b_step_core #(.LANES(LANES), .CHECK_LOADED(1'b0)) resident_model (
      .clk(clk),
      .rst_n(rst_n),
      .invalidate_model(load_accepted),
      .load(state == COMMIT),
      .load_neuron(neuron),
      .load_config(record[127:0]),
      .load_membrane(record[143:128]),
      .load_rejected(load_rejected),
      .inspect_row(inspect_row),
      .inspect_membranes(inspect_membranes),
      .start(step_accepted),
      .events(events),
      .busy(step_busy),
      .done(step_done),
      .spikes(spikes)
  );

  always @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      state <= IDLE;
      base <= 0;
      read_addr <= 0;
      neuron <= 0;
      byte_index <= 0;
      model_ready <= 0;
      load_done <= 0;
      load_error <= 0;
      upload_done <= 0;
    end else begin
      load_done <= 0;
      upload_done <= 0;
      case (state)
        IDLE: begin
          if (load_requested) begin
            if (load_accepted) begin
              base <= model_base;
              read_addr <= model_base + PARAM_BASE;
              neuron <= 0;
              byte_index <= 0;
              model_ready <= 0;
              load_error <= 0;
              state <= REQUEST;
            end else begin
              // No resident state was touched by an out-of-range command.
              load_done <= 1;
              load_error <= BAD_ADDRESS;
            end
          end else if (upload_accepted) state <= UPLOADING;
        end
        REQUEST: if (ram_ready) state <= RECEIVE;
        RECEIVE: if (ram_done) begin
          byte_index <= byte_index + 1'b1;
          case (byte_index)
            7: read_addr <= base + graph_offset;
            15: read_addr <= base + STATE_BASE + membrane_offset;
            default: read_addr <= read_addr + 1'b1;
          endcase
          state <= byte_index == 17 ? COMMIT : REQUEST;
        end
        COMMIT: begin
          if (load_rejected || neuron == 63) begin
            model_ready <= !load_rejected;
            load_error <= load_rejected ? BAD_RECORD : 2'd0;
            load_done <= 1;
            state <= IDLE;
          end else begin
            neuron <= neuron + 1'b1;
            byte_index <= 0;
            read_addr <= base + PARAM_BASE + graph_offset + 17'd8;
            state <= REQUEST;
          end
        end
        UPLOADING: if (ram_done) begin
          upload_done <= 1;
          state <= IDLE;
        end
        default: state <= IDLE;
      endcase
    end
  end

  // Every bit is replaced before COMMIT, including on retry after failure.
  // The SQI controller presents each byte for a full cycle. Capture model
  // bytes on the falling edge for the rising-edge configuration SRAM. Capture
  // the two membrane bytes on the rising edge for its falling-edge write port.
  wire capture_byte = state == RECEIVE && ram_done;
  if (LANES == 1) begin : separate_record_edges
    reg [127:0] model_record;
    reg [15:0] membrane_record;
    assign record = {membrane_record, model_record};

    always @(negedge clk) begin
      if (capture_byte && !byte_index[4]) model_record <= {ram_data, model_record[127:8]};
    end
    always @(posedge clk) begin
      if (capture_byte && byte_index[4]) membrane_record <= {ram_data, membrane_record[15:8]};
    end
  end else begin : rising_edge_record
    reg [143:0] loaded_record;
    assign record = loaded_record;

    always @(posedge clk) begin
      if (capture_byte) loaded_record <= {ram_data, loaded_record[143:8]};
    end
  end
endmodule

`default_nettype wire
