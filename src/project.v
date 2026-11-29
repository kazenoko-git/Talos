/*
 * Copyright (c) 2026 Ivan
 * SPDX-License-Identifier: Apache-2.0
 */
`default_nettype none
module tt_um_kazenoko_talos2 #(
    parameter RAM_QUAD = 1
) (
    input wire [7:0] ui_in,
    output wire [7:0] uo_out,
    input wire [7:0] uio_in,
    output wire [7:0] uio_out,
    uio_oe,
    input wire ena,
    clk,
    rst_n
);
  wire miso, irq, busy, sck, cs, mosi;
  wire core_reset_n = rst_n && ena;
  wire [3:0] qout, qoe;
  talos_spiking_core #(
      .RAM_QUAD(RAM_QUAD),
      .NEURONS(64),
      .FANIN(8),
      .CACHE_NEURONS(0)
  ) u_core (
      .clk(clk),
      .rst_n(core_reset_n),
      .host_sck(ui_in[0]),
      .host_mosi(ui_in[1]),
      .host_cs_n(ui_in[2]),
      .host_miso(miso),
      .irq(irq),
      .busy(busy),
      .ram_sck(sck),
      .ram_cs_n(cs),
      .ram_mosi(mosi),
      .ram_miso(uio_in[2]),
      .ram_qin({uio_in[5:4], uio_in[2:1]}),
      .ram_qout(qout),
      .ram_qoe(qoe)
  );
  assign uo_out  = {5'd0, busy, irq, miso};
  assign uio_out = RAM_QUAD ? {2'b0, qout[3:2], cs, qout[1:0], sck} : {4'd0, cs, 1'b0, mosi, sck};
  assign uio_oe  = ena ? (RAM_QUAD ? {2'b0, qoe[3:2], 1'b1, qoe[1:0], 1'b1} : 8'h0b) : 8'h00;
endmodule
