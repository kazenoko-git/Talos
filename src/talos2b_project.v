/*
 * Copyright (c) 2026 Ivan
 * SPDX-License-Identifier: Apache-2.0
 */
`default_nettype none

module tt_um_kazenoko_talos2b #(
`ifdef TALOS2B_IHP_SRAM
    parameter STREAM_MODEL = 1'b0,
    parameter integer RESIDENT_LANES = 1
`else
    parameter STREAM_MODEL = 1'b1,
    parameter integer RESIDENT_LANES = 2
`endif
) (
    input wire [7:0] ui_in,
    output wire [7:0] uo_out,
    input wire [7:0] uio_in,
    output wire [7:0] uio_out,
    output wire [7:0] uio_oe,
    input wire ena,
    input wire clk,
    input wire rst_n
);
  wire reset_n = ena && rst_n;
  wire host_miso, wr_en;
  wire [6:0] address;
  wire [7:0] wr_data;
  reg [7:0] rd_data;
  reg [16:0] ram_addr;
  reg [15:0] events;
  reg load_irq, step_irq, upload_irq, command_error;
  wire upload_ready, upload_done, model_ready, load_done, step_done, busy;
  wire [1:0] load_error;
  wire [63:0] spikes;
  wire ram_sck, ram_cs_n;
  wire [3:0] ram_qout, ram_qoe;

  wire control = wr_en && address == 7'h00;
  wire load_cmd = control && wr_data == 8'h01 && !busy;
  wire step_cmd = control && wr_data == 8'h02 && !busy && model_ready;
  wire ack_cmd = control && wr_data == 8'h04;
  wire upload_cmd = wr_en && address == 7'h13;
  wire irq = load_irq || step_irq || upload_irq || command_error;

  assign uo_out = {5'd0, busy, irq, host_miso};
  assign uio_out = {2'd0, ram_qout[3:2], ram_cs_n, ram_qout[1:0], ram_sck};
  assign uio_oe = ena ? {2'd0, ram_qoe[3:2], 1'b1, ram_qoe[1:0], 1'b1} : 8'd0;

  host_spi host (
      .clk(clk), .rst_n(reset_n),
      .sck(ui_in[0]), .mosi(ui_in[1]), .cs_n(ui_in[2]), .miso(host_miso),
      .wr_en(wr_en), .address(address), .wr_data(wr_data), .rd_data(rd_data)
  );

  if (STREAM_MODEL) begin : streaming
    talos2b_stream core (
        .clk(clk), .rst_n(reset_n),
        .upload_valid(upload_cmd), .upload_addr(ram_addr), .upload_data(wr_data),
        .upload_ready(upload_ready), .upload_done(upload_done),
        .load_model(load_cmd), .model_base(ram_addr), .model_ready(model_ready),
        .load_done(load_done), .load_error(load_error),
        .start(step_cmd), .events(events), .busy(busy), .step_done(step_done), .spikes(spikes),
        .ram_sck(ram_sck), .ram_cs_n(ram_cs_n),
        .ram_qout(ram_qout), .ram_qoe(ram_qoe), .ram_qin({uio_in[5:4], uio_in[2:1]})
    );
  end else begin : resident
    talos2b_load_once #(.LANES(RESIDENT_LANES)) core (
        .clk(clk), .rst_n(reset_n),
        .upload_valid(upload_cmd), .upload_addr(ram_addr), .upload_data(wr_data),
        .upload_ready(upload_ready), .upload_done(upload_done),
        .load_model(load_cmd), .model_base(ram_addr), .model_ready(model_ready),
        .load_done(load_done), .load_error(load_error),
        .start(step_cmd), .events(events), .busy(busy), .step_done(step_done), .spikes(spikes),
        .inspect_row({(6 - $clog2(RESIDENT_LANES)){1'b0}}), .inspect_membranes(),
        .ram_sck(ram_sck), .ram_cs_n(ram_cs_n),
        .ram_qout(ram_qout), .ram_qoe(ram_qoe), .ram_qin({uio_in[5:4], uio_in[2:1]})
    );
  end

  always @* begin
    case (address)
      7'h00: rd_data = {1'b0, command_error, upload_irq, step_irq,
                        load_irq, upload_ready, model_ready, busy};
      7'h01: rd_data = events[7:0];
      7'h02: rd_data = events[15:8];
      7'h03: rd_data = {6'd0, load_error};
      7'h08: rd_data = spikes[7:0];
      7'h09: rd_data = spikes[15:8];
      7'h0a: rd_data = spikes[23:16];
      7'h0b: rd_data = spikes[31:24];
      7'h0c: rd_data = spikes[39:32];
      7'h0d: rd_data = spikes[47:40];
      7'h0e: rd_data = spikes[55:48];
      7'h0f: rd_data = spikes[63:56];
      7'h10: rd_data = ram_addr[7:0];
      7'h11: rd_data = ram_addr[15:8];
      7'h12: rd_data = {7'd0, ram_addr[16]};
      default: rd_data = 0;
    endcase
  end

  always @(posedge clk or negedge reset_n) begin
    if (!reset_n) begin
      ram_addr <= 0;
      events <= 0;
      load_irq <= 0;
      step_irq <= 0;
      upload_irq <= 0;
      command_error <= 0;
    end else begin
      if (wr_en) begin
        case (address)
          7'h01: events[7:0] <= wr_data;
          7'h02: events[15:8] <= wr_data;
          7'h10: ram_addr[7:0] <= wr_data;
          7'h11: ram_addr[15:8] <= wr_data;
          7'h12: ram_addr[16] <= wr_data[0];
          7'h13: if (upload_ready) ram_addr <= ram_addr + 1'b1;
          default: ;
        endcase
      end
      if (ack_cmd) begin
        load_irq <= 0;
        step_irq <= 0;
        upload_irq <= 0;
        command_error <= 0;
      end
      if (load_done) load_irq <= 1;
      if (step_done) step_irq <= 1;
      if (upload_done) upload_irq <= 1;
      if ((control && !(load_cmd || step_cmd || ack_cmd)) ||
          (upload_cmd && !upload_ready)) command_error <= 1;
    end
  end
endmodule

`default_nettype wire
