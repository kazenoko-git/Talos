/*
 * Copyright (c) 2026 Ivan
 * SPDX-License-Identifier: Apache-2.0
 */
`timescale 1ns / 1ps
module tb_spiking_system;
  parameter integer NEURONS = 32, FANIN = 8, CACHE_NEURONS = 0, RAM_QUAD = 0;
  reg clk, rst_n, host_sck, host_cs_n, host_mosi;
  wire host_miso, irq, busy, ram_sck, ram_cs_n, ram_mosi, ram_miso;
  wire [3:0] qin, qout, qoe;
  talos_spiking_core #(
      .NEURONS(NEURONS),
      .FANIN(FANIN),
      .CACHE_NEURONS(CACHE_NEURONS),
      .RAM_QUAD(RAM_QUAD)
  ) u_core (
      .clk(clk),
      .rst_n(rst_n),
      .host_sck(host_sck),
      .host_cs_n(host_cs_n),
      .host_mosi(host_mosi),
      .host_miso(host_miso),
      .irq(irq),
      .busy(busy),
      .ram_sck(ram_sck),
      .ram_cs_n(ram_cs_n),
      .ram_mosi(ram_mosi),
      .ram_miso(ram_miso),
      .ram_qin(qin),
      .ram_qout(qout),
      .ram_qoe(qoe)
  );
  spi_sram_model u_memory (
      .sck (ram_sck),
      .cs_n(ram_cs_n),
      .mosi(RAM_QUAD ? qout[0] : ram_mosi),
      .miso(ram_miso),
      .qin (qin),
      .qout(qout),
      .qoe (qoe)
  );
endmodule
