/*
 * Copyright (c) 2026 Ivan
 * SPDX-License-Identifier: Apache-2.0
 */
// Remote logic-validation build: actual Talos core + FPGA-local serial SRAM.
`default_nettype none
module tt_fpga_top (
    input wire [7:0] ui_in,
    output wire [7:0] uo_out,
    input wire clk,
    rst_n
);
  wire [7:0] unused_oe;
  wire [3:0] qin;
  wire [7:0] memory_pins;
  tt_um_kazenoko_talos2 u_submission (
      .ui_in({5'b0, ui_in[6:4]}),
      .uo_out(uo_out),
      .uio_in({2'b0, qin[3:2], 1'b0, qin[1:0], 1'b0}),
      .uio_out(memory_pins),
      .uio_oe(unused_oe),
      .clk(clk),
      .rst_n(rst_n),
      .ena(1'b1)
  );
  talos_fpga_sram u_memory (
      .clk  (clk),
      .rst_n(rst_n),
      .sck  (memory_pins[0]),
      .cs_n (memory_pins[3]),
      .qout ({memory_pins[5:4], memory_pins[2:1]}),
      .qin  (qin)
  );
endmodule
