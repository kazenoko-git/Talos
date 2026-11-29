/*
 * Copyright (c) 2026 Ivan
 * SPDX-License-Identifier: Apache-2.0
 */
`default_nettype none
`timescale 1ns / 1ps
// External-pin-only harness: identical connections for RTL and routed gates.
module tb;
  reg clk, rst_n, ena, host_sck, host_mosi, host_cs_n;
  wire [7:0] uo, uio_out, uio_oe;
  wire [3:0] qin, qout, qoe;
  wire host_miso = uo[0], irq = uo[1], busy = uo[2];
  wire ram_miso;
`ifdef GL_TEST
  // The manufactured netlist exposes inout power pins, which require nets.
  wire VPWR = 1'b1;
  wire VGND = 1'b0;
`endif
  assign qout = {uio_out[5:4], uio_out[2:1]};
  assign qoe  = {uio_oe[5:4], uio_oe[2:1]};
  tt_um_kazenoko_talos2 user_project (
`ifdef GL_TEST
      .VPWR(VPWR),
      .VGND(VGND),
`endif
      .ui_in({5'b0, host_cs_n, host_mosi, host_sck}),
      .uo_out(uo),
      .uio_in({2'b0, qin[3:2], 1'b0, qin[1:0], 1'b0}),
      .uio_out(uio_out),
      .uio_oe(uio_oe),
      .ena(ena),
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
  initial begin
    $dumpfile("tb.fst");
    // Top-level pins only: avoid enormous internal gate/SRAM waveforms in CI.
    $dumpvars(1, tb);
  end
endmodule
`default_nettype wire
