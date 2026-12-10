/*
 * Copyright (c) 2026 Ivan
 * SPDX-License-Identifier: Apache-2.0
 */
`default_nettype none

// Loads 2,640-byte Talos 3 models from external SQI SRAM or direct host SPI commits.
module talos3_loader #(
    parameter integer RAM_HALF_PERIOD = 2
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
    input wire direct_commit,
    input wire [7:0] direct_neuron,
    input wire [63:0] direct_config,
    input wire signed [15:0] direct_membrane,
    input wire clear_model,
    output reg model_ready,
    output reg load_done,
    output reg [1:0] load_error,
    output wire loader_busy,
    output wire invalidate_model,
    output wire array_load,
    output wire [7:0] load_neuron,
    output wire [63:0] load_config,
    output wire signed [15:0] load_membrane,
    input wire load_rejected,
    output reg xbar_wr,
    output reg [5:0] xbar_wr_addr,
    output reg [5:0] xbar_wr_data,
    output reg io_cfg_wr,
    output reg [3:0] io_cfg_wr_addr,
    output reg [7:0] io_cfg_wr_data,
    output wire ram_sck,
    output wire ram_cs_n,
    output wire [3:0] ram_qout,
    output wire [3:0] ram_qoe,
    input wire [3:0] ram_qin
);
  localparam [2:0] IDLE = 3'd0, REQ_NEURON = 3'd1, RECV_NEURON = 3'd2, COMMIT_NEURON = 3'd3,
                   REQ_TAIL = 3'd4, RECV_TAIL = 3'd5, UPLOADING = 3'd6, DIRECT_COMMIT = 3'd7;
  localparam [1:0] ERR_NONE = 2'd0, ERR_BAD_ADDR = 2'd1, ERR_BAD_RECORD = 2'd2;
  localparam [16:0] CONFIG_BYTES = 17'd2048;
  localparam [16:0] TAIL_OFFSET = 17'd2560;
  localparam [16:0] LAST_MODEL_BASE = 17'd128432;  // 131072 - 2640

  reg [2:0] state;
  reg [16:0] base, read_addr;
  reg [7:0] neuron;
  reg [3:0] byte_index;
  reg [6:0] tail_index;
  reg [63:0] cfg_shift;
  reg [15:0] mem_shift;

  wire ram_ready, ram_done;
  wire [7:0] ram_data;

  wire req_valid = (state == REQ_NEURON) || (state == REQ_TAIL) ||
                   (state == IDLE && upload_valid && ram_ready);
  wire req_write = (state == IDLE && upload_valid);
  wire req_more = (state == REQ_NEURON) ? (byte_index != 4'd7 && byte_index != 4'd9) :
                  (state == REQ_TAIL) ? (tail_index != 7'd79) : 1'b0;
  wire [16:0] req_addr = (state == IDLE && upload_valid) ? upload_addr : read_addr;
  wire [7:0] req_data = (state == IDLE && upload_valid) ? upload_data : 8'd0;

  sqi_ram #(.HALF_PERIOD(RAM_HALF_PERIOD)) ram (
      .clk(clk),
      .rst_n(rst_n),
      .cancel(1'b0),
      .req_valid(req_valid),
      .req_write(req_write),
      .req_more(req_more),
      .req_addr(req_addr),
      .req_data(req_data),
      .req_ready(ram_ready),
      .done(ram_done),
      .read_data(ram_data),
      .ram_sck(ram_sck),
      .ram_cs_n(ram_cs_n),
      .sio_out(ram_qout),
      .sio_oe(ram_qoe),
      .sio_in(ram_qin)
  );

  assign loader_busy = (state != IDLE);
  assign upload_ready = (state == IDLE) && ram_ready;
  assign invalidate_model = clear_model || (state == IDLE && load_model && model_base <= LAST_MODEL_BASE);
  assign array_load = (state == COMMIT_NEURON) || (state == DIRECT_COMMIT);
  assign load_neuron = (state == DIRECT_COMMIT) ? direct_neuron : neuron;
  assign load_config = (state == DIRECT_COMMIT) ? direct_config : cfg_shift;
  assign load_membrane = (state == DIRECT_COMMIT) ? direct_membrane : $signed(mem_shift);

  always @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      state <= IDLE;
      base <= 17'd0;
      read_addr <= 17'd0;
      neuron <= 8'd0;
      byte_index <= 4'd0;
      tail_index <= 7'd0;
      cfg_shift <= 64'd0;
      mem_shift <= 16'd0;
      model_ready <= 1'b0;
      load_done <= 1'b0;
      load_error <= ERR_NONE;
      upload_done <= 1'b0;
      xbar_wr <= 1'b0;
      xbar_wr_addr <= 6'd0;
      xbar_wr_data <= 6'd0;
      io_cfg_wr <= 1'b0;
      io_cfg_wr_addr <= 4'd0;
      io_cfg_wr_data <= 8'd0;
    end else begin
      load_done <= 1'b0;
      upload_done <= 1'b0;
      xbar_wr <= 1'b0;
      io_cfg_wr <= 1'b0;

      if (clear_model && state == IDLE) begin
        model_ready <= 1'b0;
        load_error <= ERR_NONE;
      end

      case (state)
        IDLE: begin
          if (load_model) begin
            if (model_base <= LAST_MODEL_BASE) begin
              base <= model_base;
              read_addr <= model_base;
              neuron <= 8'd0;
              byte_index <= 4'd0;
              tail_index <= 7'd0;
              model_ready <= 1'b0;
              load_error <= ERR_NONE;
              state <= REQ_NEURON;
            end else begin
              load_done <= 1'b1;
              load_error <= ERR_BAD_ADDR;
            end
          end else if (direct_commit) begin
            load_error <= ERR_NONE;
            state <= DIRECT_COMMIT;
          end else if (upload_valid && ram_ready) begin
            state <= UPLOADING;
          end
        end

        REQ_NEURON: begin
          if (ram_ready) state <= RECV_NEURON;
        end

        RECV_NEURON: begin
          if (ram_done) begin
            if (byte_index < 4'd8) cfg_shift <= {ram_data, cfg_shift[63:8]};
            else mem_shift <= {ram_data, mem_shift[15:8]};
            byte_index <= byte_index + 1'b1;
            if (byte_index == 4'd7) begin
              read_addr <= base + CONFIG_BYTES + {7'd0, neuron, 1'b0};
            end else begin
              read_addr <= read_addr + 1'b1;
            end
            state <= (byte_index == 4'd9) ? COMMIT_NEURON : REQ_NEURON;
          end
        end

        // Hold array_load high for one full cycle: negedge writes membrane, posedge writes config.
        COMMIT_NEURON: begin
          if (load_rejected) begin
            model_ready <= 1'b0;
            load_error <= ERR_BAD_RECORD;
            load_done <= 1'b1;
            state <= IDLE;
          end else if (neuron == 8'd255) begin
            read_addr <= base + TAIL_OFFSET;
            tail_index <= 7'd0;
            state <= REQ_TAIL;
          end else begin
            neuron <= neuron + 1'b1;
            byte_index <= 4'd0;
            read_addr <= base + {6'd0, neuron + 8'd1, 3'b000};
            state <= REQ_NEURON;
          end
        end

        REQ_TAIL: begin
          if (ram_ready) state <= RECV_TAIL;
        end

        RECV_TAIL: begin
          if (ram_done) begin
            if (tail_index < 7'd64) begin
              xbar_wr <= 1'b1;
              xbar_wr_addr <= tail_index[5:0];
              xbar_wr_data <= ram_data[5:0];
            end else begin
              io_cfg_wr <= 1'b1;
              io_cfg_wr_addr <= tail_index[3:0];
              io_cfg_wr_data <= ram_data;
            end
            if (tail_index == 7'd79) begin
              model_ready <= 1'b1;
              load_error <= ERR_NONE;
              load_done <= 1'b1;
              state <= IDLE;
            end else begin
              tail_index <= tail_index + 1'b1;
              read_addr <= read_addr + 1'b1;
              state <= REQ_TAIL;
            end
          end
        end

        UPLOADING: begin
          if (ram_done) begin
            upload_done <= 1'b1;
            state <= IDLE;
          end
        end

        DIRECT_COMMIT: begin
          if (load_rejected) begin
            load_error <= ERR_BAD_RECORD;
          end else begin
            model_ready <= 1'b1;
            load_error <= ERR_NONE;
          end
          load_done <= 1'b1;
          state <= IDLE;
        end

        default: state <= IDLE;
      endcase
    end
  end
endmodule

`default_nettype wire
