/*
 * Copyright (c) 2026 Ivan
 * SPDX-License-Identifier: Apache-2.0
 */
`default_nettype none

module tt_um_kazenoko_talos3 #(
    parameter integer RAM_HALF_PERIOD = 2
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
  wire core_reset_n = ena && rst_n;
  wire host_miso, irq, busy;
  wire ram_sck, ram_cs_n;
  wire [3:0] ram_qout, ram_qoe;
  wire [4:0] uo_pins;
  wire [1:0] uio_pins_out, uio_pins_oe;

  talos3_core #(.RAM_HALF_PERIOD(RAM_HALF_PERIOD)) u_core (
      .clk(clk),
      .rst_n(core_reset_n),
      .host_sck(ui_in[0]),
      .host_mosi(ui_in[1]),
      .host_cs_n(ui_in[2]),
      .host_miso(host_miso),
      .irq(irq),
      .busy(busy),
      .ram_sck(ram_sck),
      .ram_cs_n(ram_cs_n),
      .ram_qout(ram_qout),
      .ram_qoe(ram_qoe),
      .ram_qin({uio_in[5:4], uio_in[2:1]}),
      .pins_in_raw({uio_in[7:6], ui_in[7:3]}),
      .uo_pins(uo_pins),
      .uio_pins_out(uio_pins_out),
      .uio_pins_oe(uio_pins_oe)
  );

  assign uo_out = {uo_pins, busy, irq, host_miso};
  assign uio_out = {uio_pins_out, ram_qout[3:2], ram_cs_n, ram_qout[1:0], ram_sck};
  assign uio_oe = ena ? {uio_pins_oe, ram_qoe[3:2], 1'b1, ram_qoe[1:0], 1'b1} : 8'h00;
endmodule

`default_nettype wire
