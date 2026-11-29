/*
 * Copyright (c) 2026 Ivan
 * SPDX-License-Identifier: Apache-2.0
 */
`timescale 1ns / 1ps
module tb_fpga_system;
  reg clk, rst_n, host_sck, host_cs_n, host_mosi;
  wire [7:0] uo;
  wire host_miso = uo[0], irq = uo[1], busy = uo[2];
  tt_fpga_top u_fpga (
      .clk(clk),
      .rst_n(rst_n),
      .uo_out(uo),
      .ui_in({1'b0, host_cs_n, host_mosi, host_sck, 4'b0})
  );
endmodule
