/*
 * Copyright (c) 2026 Ivan
 * SPDX-License-Identifier: Apache-2.0
 */
`timescale 1ns / 1ps
// Exercise the submission defaults and actual Tiny Tapeout pin mapping.
module tb_submission_system;
  reg clk, rst_n, host_sck, host_cs_n, host_mosi;
  wire [7:0] uo, uio_out, uio_oe;
  wire [3:0] qin, qout, qoe;
  wire host_miso = uo[0], irq = uo[1], busy = uo[2];
  wire ram_miso;
  assign qout = {uio_out[5:4], uio_out[2:1]};
  assign qoe  = {uio_oe[5:4], uio_oe[2:1]};
  tt_um_kazenoko_talos2 u_submission (
      .ui_in({5'b0, host_cs_n, host_mosi, host_sck}),
      .uo_out(uo),
      .uio_in({2'b0, qin[3:2], 1'b0, qin[1:0], 1'b0}),
      .uio_out(uio_out),
      .uio_oe(uio_oe),
      .ena(1'b1),
      .clk(clk),
      .rst_n(rst_n)
  );
  spi_sram_model u_memory (
      .sck (uio_out[0]),
      .cs_n(uio_out[3]),
      .mosi(qout[0]),
      .miso(ram_miso),
      .qin (qin),
      .qout(qout),
      .qoe (qoe)
  );
endmodule
