/*
 * Copyright (c) 2026 Ivan
 * SPDX-License-Identifier: Apache-2.0
 */
`default_nettype none

// Top integration core: Host SPI register map, SQI loader, 256-neuron array, and I/O engine.
module talos3_core #(
    parameter integer RAM_HALF_PERIOD = 2
) (
    input wire clk,
    input wire rst_n,
    input wire host_sck,
    input wire host_mosi,
    input wire host_cs_n,
    output wire host_miso,
    output wire irq,
    output wire busy,
    output wire ram_sck,
    output wire ram_cs_n,
    output wire [3:0] ram_qout,
    output wire [3:0] ram_qoe,
    input wire [3:0] ram_qin,
    input wire [6:0] pins_in_raw,
    output wire [4:0] uo_pins,
    output wire [1:0] uio_pins_out,
    output wire [1:0] uio_pins_oe
);
  wire wr_en;
  wire [6:0] address;
  wire [7:0] wr_data;
  reg [7:0] rd_data;

  host_spi host (
      .clk(clk),
      .rst_n(rst_n),
      .sck(host_sck),
      .cs_n(host_cs_n),
      .mosi(host_mosi),
      .miso(host_miso),
      .wr_en(wr_en),
      .address(address),
      .wr_data(wr_data),
      .rd_data(rd_data)
  );

  reg [16:0] ram_addr;
  reg [15:0] host_events;
  reg [5:0] last_row, xbar_addr;
  reg [7:0] inspect_neuron, direct_neuron;
  reg [63:0] direct_cfg;
  reg [15:0] direct_mem;
  reg [7:0] tx_hold_shadow;
  reg direct_commit_active;
  reg load_irq, step_irq, upload_irq, proto_irq, command_error;

  wire signed [15:0] direct_mem_signed = direct_mem;

  wire loader_busy, array_busy;
  assign busy = loader_busy || array_busy;

  wire upload_ready, upload_done, model_ready, load_done;
  wire [1:0] load_error;
  wire invalidate_model, array_load, load_rejected;
  wire [7:0] load_neuron;
  wire [63:0] load_config;
  wire signed [15:0] load_membrane;
  wire loader_xbar_wr, io_cfg_wr_ldr;
  wire [5:0] loader_xbar_addr, loader_xbar_data;
  wire [3:0] io_cfg_addr_ldr;
  wire [7:0] io_cfg_data_ldr;

  wire control = wr_en && (address == 7'h00);
  wire load_cmd = control && (wr_data == 8'h01) && !busy;
  wire step_cmd = control && (wr_data == 8'h02) && !busy && model_ready;
  wire ack_cmd = control && (wr_data == 8'h04);
  wire proto_start_cmd = control && (wr_data == 8'h08) && !busy && model_ready;
  wire direct_commit_cmd = control && (wr_data == 8'h10) && !busy;
  wire io_reset_cmd = control && (wr_data == 8'h20) && !busy;
  wire clear_model_cmd = control && (wr_data == 8'h40) && !busy;
  wire upload_cmd = wr_en && (address == 7'h13);
  wire host_xbar_wr = wr_en && (address == 7'h0e) && !busy;

  assign irq = load_irq || step_irq || upload_irq || proto_irq || command_error;

  wire [5:0] xbar_rdata;
  wire signed [15:0] inspect_membrane;
  wire step_start, step_done;
  wire [15:0] step_events;
  wire [255:0] spikes;

  wire [7:0] io_cfg_rd_data, tx_data, rx_data, io_status;
  wire [6:0] pin_in_sync, pin_out_live;
  wire proto_done_pulse;

  talos3_loader #(.RAM_HALF_PERIOD(RAM_HALF_PERIOD)) loader (
      .clk(clk),
      .rst_n(rst_n),
      .upload_valid(upload_cmd),
      .upload_addr(ram_addr),
      .upload_data(wr_data),
      .upload_ready(upload_ready),
      .upload_done(upload_done),
      .load_model(load_cmd),
      .model_base(ram_addr),
      .direct_commit(direct_commit_cmd),
      .direct_neuron(direct_neuron),
      .direct_config(direct_cfg),
      .direct_membrane(direct_mem_signed),
      .clear_model(clear_model_cmd),
      .model_ready(model_ready),
      .load_done(load_done),
      .load_error(load_error),
      .loader_busy(loader_busy),
      .invalidate_model(invalidate_model),
      .array_load(array_load),
      .load_neuron(load_neuron),
      .load_config(load_config),
      .load_membrane(load_membrane),
      .load_rejected(load_rejected),
      .xbar_wr(loader_xbar_wr),
      .xbar_wr_addr(loader_xbar_addr),
      .xbar_wr_data(loader_xbar_data),
      .io_cfg_wr(io_cfg_wr_ldr),
      .io_cfg_wr_addr(io_cfg_addr_ldr),
      .io_cfg_wr_data(io_cfg_data_ldr),
      .ram_sck(ram_sck),
      .ram_cs_n(ram_cs_n),
      .ram_qout(ram_qout),
      .ram_qoe(ram_qoe),
      .ram_qin(ram_qin)
  );

  talos3_array_core array (
      .clk(clk),
      .rst_n(rst_n),
      .invalidate_model(invalidate_model),
      .load(array_load),
      .load_neuron(load_neuron),
      .load_config(load_config),
      .load_membrane(load_membrane),
      .load_rejected(load_rejected),
      .xbar_write(loader_xbar_wr || host_xbar_wr),
      .xbar_addr(loader_xbar_wr ? loader_xbar_addr : xbar_addr),
      .xbar_wdata(loader_xbar_wr ? loader_xbar_data : wr_data[5:0]),
      .xbar_rdata(xbar_rdata),
      .last_row(last_row),
      .inspect_neuron(inspect_neuron),
      .inspect_membrane(inspect_membrane),
      .start(step_start),
      .events(step_events),
      .busy(array_busy),
      .done(step_done),
      .spikes(spikes)
  );

  talos3_io_engine io (
      .clk(clk),
      .rst_n(rst_n),
      .io_reset(io_reset_cmd || clear_model_cmd),
      .proto_start(proto_start_cmd),
      .ack_state(ack_cmd),
      .cfg_wr_en(wr_en && (address[6:4] == 3'h2)),
      .cfg_wr_addr(address[3:0]),
      .cfg_wr_data(wr_data),
      .cfg_rd_data(io_cfg_rd_data),
      .loader_cfg_wr(io_cfg_wr_ldr),
      .loader_cfg_addr(io_cfg_addr_ldr),
      .loader_cfg_data(io_cfg_data_ldr),
      .tx_data_wr(wr_en && (address == 7'h07)),
      .tx_data_wdata(wr_data),
      .tx_hold_wr(wr_en && (address == 7'h0f)),
      .tx_hold_wdata(wr_data),
      .tx_data(tx_data),
      .rx_data(rx_data),
      .host_events(host_events),
      .manual_step_req(step_cmd),
      .step_busy(busy),
      .step_done(step_done),
      .act_spikes(spikes[207:192]),
      .step_start(step_start),
      .step_events(step_events),
      .io_status(io_status),
      .proto_done_pulse(proto_done_pulse),
      .pins_in_raw(pins_in_raw),
      .pin_in_sync(pin_in_sync),
      .pin_out_live(pin_out_live),
      .uo_pins(uo_pins),
      .uio_pins_out(uio_pins_out),
      .uio_pins_oe(uio_pins_oe)
  );

  always @* begin
    if (address[6:5] == 2'b10) begin
      rd_data = spikes[8*address[4:0]+:8];
    end else if (address[6:4] == 3'h2) begin
      rd_data = io_cfg_rd_data;
    end else begin
      case (address)
        7'h00: rd_data = {proto_irq, command_error, upload_irq, step_irq,
                          load_irq, upload_ready, model_ready, busy};
        7'h01: rd_data = host_events[7:0];
        7'h02: rd_data = host_events[15:8];
        7'h03: rd_data = {6'd0, load_error};
        7'h04: rd_data = {2'd0, last_row};
        7'h05: rd_data = io_status;
        7'h06: rd_data = rx_data;
        7'h07: rd_data = tx_data;
        7'h08: rd_data = {1'b0, pin_in_sync};
        7'h09: rd_data = {1'b0, pin_out_live};
        7'h0a: rd_data = inspect_neuron;
        7'h0b: rd_data = inspect_membrane[7:0];
        7'h0c: rd_data = inspect_membrane[15:8];
        7'h0d: rd_data = {2'd0, xbar_addr};
        7'h0e: rd_data = {2'd0, xbar_rdata};
        7'h0f: rd_data = tx_hold_shadow;
        7'h10: rd_data = ram_addr[7:0];
        7'h11: rd_data = ram_addr[15:8];
        7'h12: rd_data = {7'd0, ram_addr[16]};
        7'h14: rd_data = direct_cfg[7:0];
        7'h15: rd_data = direct_cfg[15:8];
        7'h16: rd_data = direct_cfg[23:16];
        7'h17: rd_data = direct_cfg[31:24];
        7'h18: rd_data = direct_cfg[39:32];
        7'h19: rd_data = direct_cfg[47:40];
        7'h1a: rd_data = direct_cfg[55:48];
        7'h1b: rd_data = direct_cfg[63:56];
        7'h1c: rd_data = direct_mem[7:0];
        7'h1d: rd_data = direct_mem[15:8];
        7'h1e: rd_data = direct_neuron;
        default: rd_data = 8'd0;
      endcase
    end
  end

  always @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      ram_addr <= 17'd0;
      host_events <= 16'd0;
      last_row <= 6'd63;
      xbar_addr <= 6'd0;
      inspect_neuron <= 8'd0;
      direct_neuron <= 8'd0;
      direct_cfg <= 64'd0;
      direct_mem <= 16'd0;
      tx_hold_shadow <= 8'd0;
      direct_commit_active <= 1'b0;
      load_irq <= 1'b0;
      step_irq <= 1'b0;
      upload_irq <= 1'b0;
      proto_irq <= 1'b0;
      command_error <= 1'b0;
    end else begin
      if (wr_en) begin
        case (address)
          7'h01: host_events[7:0] <= wr_data;
          7'h02: host_events[15:8] <= wr_data;
          7'h04: last_row <= wr_data[5:0];
          7'h0a: inspect_neuron <= wr_data;
          7'h0d: xbar_addr <= wr_data[5:0];
          7'h0e: if (!busy) xbar_addr <= xbar_addr + 1'b1;
          7'h0f: tx_hold_shadow <= wr_data;
          7'h10: ram_addr[7:0] <= wr_data;
          7'h11: ram_addr[15:8] <= wr_data;
          7'h12: ram_addr[16] <= wr_data[0];
          7'h13: if (upload_ready) ram_addr <= ram_addr + 1'b1;
          7'h14: direct_cfg[7:0] <= wr_data;
          7'h15: direct_cfg[15:8] <= wr_data;
          7'h16: direct_cfg[23:16] <= wr_data;
          7'h17: direct_cfg[31:24] <= wr_data;
          7'h18: direct_cfg[39:32] <= wr_data;
          7'h19: direct_cfg[47:40] <= wr_data;
          7'h1a: direct_cfg[55:48] <= wr_data;
          7'h1b: direct_cfg[63:56] <= wr_data;
          7'h1c: direct_mem[7:0] <= wr_data;
          7'h1d: direct_mem[15:8] <= wr_data;
          7'h1e: direct_neuron <= wr_data;
          default: ;
        endcase
      end

      if (direct_commit_cmd) direct_commit_active <= 1'b1;
      if (direct_commit_active && load_done) begin
        direct_commit_active <= 1'b0;
        if (load_error == 2'd0) direct_neuron <= direct_neuron + 1'b1;
      end

      if (ack_cmd) begin
        load_irq <= 1'b0;
        step_irq <= 1'b0;
        upload_irq <= 1'b0;
        proto_irq <= 1'b0;
        command_error <= 1'b0;
      end
      if (load_done) load_irq <= 1'b1;
      if (step_done) step_irq <= 1'b1;
      if (upload_done) upload_irq <= 1'b1;
      if (proto_done_pulse) proto_irq <= 1'b1;

      if ((control && !(load_cmd || step_cmd || ack_cmd || proto_start_cmd ||
                        direct_commit_cmd || io_reset_cmd || clear_model_cmd)) ||
          (upload_cmd && !upload_ready)) begin
        command_error <= 1'b1;
      end
    end
  end
endmodule

`default_nettype wire
