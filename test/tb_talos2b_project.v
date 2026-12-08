/*
 * Copyright (c) 2026 Ivan
 * SPDX-License-Identifier: Apache-2.0
 */
`timescale 1ns / 1ps

module tb_talos2b_project #(
    parameter STREAM_MODEL = 1,
    parameter integer RESIDENT_LANES = 2
);
  reg clk, rst_n, ena, host_sck, host_mosi, host_cs_n;
  wire [7:0] uo, uio_in, uio_out, uio_oe;
  wire host_miso = uo[0];
  wire [3:0] qin;
  assign uio_in = {2'b0, qin[3:2], 1'b0, qin[1:0], 1'b0};

  tt_um_kazenoko_talos2b #(.STREAM_MODEL(STREAM_MODEL), .RESIDENT_LANES(RESIDENT_LANES)) dut (
      .clk(clk), .rst_n(rst_n), .ena(ena),
      .ui_in({5'd0, host_cs_n, host_mosi, host_sck}), .uo_out(uo),
      .uio_in(uio_in), .uio_out(uio_out), .uio_oe(uio_oe)
  );

  spi_sram_model u_memory (
      .sck(uio_out[0]), .cs_n(uio_out[3]), .mosi(uio_out[1]), .miso(),
      .qin(qin), .qout({uio_out[5:4], uio_out[2:1]}), .qoe({uio_oe[5:4], uio_oe[2:1]})
  );
endmodule
