/*
 * Copyright (c) 2026 Ivan
 * SPDX-License-Identifier: Apache-2.0
 */
`timescale 1ns / 1ps

module tb_talos2b_load_once;
  reg clk, rst_n, upload_valid, load_model, start;
  reg [16:0] upload_addr, model_base;
  reg [7:0] upload_data;
  reg [15:0] events;
  reg [4:0] inspect_row;
  wire upload_ready, upload_done, model_ready, load_done, busy, step_done;
  wire [1:0] load_error;
  wire [63:0] spikes;
  wire [31:0] inspect_membranes;
  wire ram_sck, ram_cs_n;
  wire [3:0] ram_qout, ram_qoe, ram_qin;

  talos2b_load_once dut (.*);
  spi_sram_model memory (
      .sck(ram_sck),
      .cs_n(ram_cs_n),
      .mosi(ram_qout[0]),
      .miso(),
      .qout(ram_qout),
      .qoe(ram_qoe),
      .qin(ram_qin)
  );
endmodule
