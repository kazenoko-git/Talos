/*
 * Copyright (c) 2026 Ivan
 * SPDX-License-Identifier: Apache-2.0
 */
`default_nettype none

module talos2b_ihp_config_bank (
    input wire clk,
    input wire rst_n,
    input wire enable,
    input wire write_enable,
    input wire [5:0] address,
    input wire [119:0] data_in,
    output wire [119:0] data_out
);
  wire [127:0] read_word;
  wire [127:0] write_word = {8'd0, data_in};
  assign data_out = read_word[119:0];

  // Present one shared command half a cycle before both macros capture it.
  // Clear the enables asynchronously so reset cancels a staged command.
  reg [5:0] address_q;
  reg read_q, write_q;
  always @(negedge clk) address_q <= address;
  always @(negedge clk or negedge rst_n) begin
    if (!rst_n) begin
      read_q <= 0;
      write_q <= 0;
    end else begin
      read_q <= enable && !write_enable;
      write_q <= enable && write_enable;
    end
  end

  for (genvar word = 0; word < 2; word = word + 1) begin : config_word
    RM_IHPSG13_1P_64x64_c2_bm_bist sram (
        .A_CLK(clk), .A_MEN(read_q || write_q), .A_WEN(write_q),
        .A_REN(read_q), .A_ADDR(address_q),
        .A_DIN(write_word[64*word+:64]), .A_DLY(1'b1),
        .A_DOUT(read_word[64*word+:64]), .A_BM({64{1'b1}}),
        .A_BIST_CLK(1'b0), .A_BIST_EN(1'b0), .A_BIST_MEN(1'b0),
        .A_BIST_WEN(1'b0), .A_BIST_REN(1'b0), .A_BIST_ADDR(6'd0),
        .A_BIST_DIN(64'd0), .A_BIST_BM(64'd0)
    );
  end
endmodule

module talos2b_ihp_membrane_bank (
    input wire clk,
    input wire write_enable,
    input wire [5:0] write_address,
    input wire [15:0] data_in,
    input wire read_enable,
    input wire [5:0] read_address,
    output wire [15:0] data_out
);
  wire [21:0] read_word;
  // Inspection can overlap an idle load. Avoid a same-address port collision.
  wire read_port_enable = read_enable && !(write_enable && write_address == read_address);
  assign data_out = read_word[15:0];

  // The retirement logic makes a write available after a rising edge.
  // Commit it on the falling edge before the next rising edge retires the row.
  // The read port stays on the rising edge to preserve the compute pipeline.
  wire write_clk = ~clk;
  RM_IHPSG13_2P_64x22_c2_bm_bist sram (
      .A_CLK(write_clk), .A_MEN(write_enable), .A_WEN(write_enable),
      .A_REN(1'b0), .A_ADDR(write_address), .A_DIN({6'd0, data_in}),
      .A_DLY(1'b1), .A_DOUT(), .A_BM({22{1'b1}}),
      .A_BIST_CLK(1'b0), .A_BIST_EN(1'b0), .A_BIST_MEN(1'b0),
      .A_BIST_WEN(1'b0), .A_BIST_REN(1'b0), .A_BIST_ADDR(6'd0),
      .A_BIST_DIN(22'd0), .A_BIST_BM(22'd0),
      .B_CLK(clk), .B_MEN(read_port_enable), .B_WEN(1'b0),
      .B_REN(read_port_enable), .B_ADDR(read_address), .B_DIN(22'd0),
      .B_DLY(1'b1), .B_DOUT(read_word), .B_BM(22'd0),
      .B_BIST_CLK(1'b0), .B_BIST_EN(1'b0), .B_BIST_MEN(1'b0),
      .B_BIST_WEN(1'b0), .B_BIST_REN(1'b0), .B_BIST_ADDR(6'd0),
      .B_BIST_DIN(22'd0), .B_BIST_BM(22'd0)
  );
endmodule

`default_nettype wire
