/*
 * Copyright (c) 2026 Ivan
 * SPDX-License-Identifier: Apache-2.0
 */
`default_nettype none

module talos3_config_bank (
    input wire clk,
    input wire enable,
    input wire write_enable,
    input wire [5:0] address,
    input wire [63:0] data_in,
    output wire [63:0] data_out
);
`ifdef TALOS3_IHP_SRAM
  RM_IHPSG13_1P_64x64_c2_bm_bist sram (
      .A_CLK(clk),
      .A_MEN(enable),
      .A_WEN(write_enable),
      .A_REN(enable && !write_enable),
      .A_ADDR(address),
      .A_DIN(data_in),
      .A_DLY(1'b1),
      .A_DOUT(data_out),
      .A_BM({64{1'b1}}),
      .A_BIST_CLK(1'b0),
      .A_BIST_EN(1'b0),
      .A_BIST_MEN(1'b0),
      .A_BIST_WEN(1'b0),
      .A_BIST_REN(1'b0),
      .A_BIST_ADDR(6'd0),
      .A_BIST_DIN(64'd0),
      .A_BIST_BM(64'd0)
  );
`else
  reg [63:0] read_word;
  reg [63:0] words [0:63];
  assign data_out = read_word;

  always @(posedge clk) begin
    if (enable) begin
      if (write_enable) words[address] <= data_in;
      else read_word <= words[address];
    end
  end
`endif
endmodule

module talos3_membrane_bank (
    input wire clk,
    input wire write_enable,
    input wire [5:0] write_address,
    input wire [15:0] data_in,
    input wire read_enable,
    input wire [5:0] read_address,
    output wire [15:0] data_out
);
  // Avoid same-address port collisions during idle inspection or loading.
  wire read_port_enable = read_enable && !(write_enable && write_address == read_address);

`ifdef TALOS3_IHP_SRAM
  wire [21:0] read_word;
  wire write_clk = ~clk;
  assign data_out = read_word[15:0];

  RM_IHPSG13_2P_64x22_c2_bm_bist sram (
      .A_CLK(write_clk),
      .A_MEN(write_enable),
      .A_WEN(write_enable),
      .A_REN(1'b0),
      .A_ADDR(write_address),
      .A_DIN({6'd0, data_in}),
      .A_DLY(1'b1),
      .A_DOUT(),
      .A_BM({22{1'b1}}),
      .A_BIST_CLK(1'b0),
      .A_BIST_EN(1'b0),
      .A_BIST_MEN(1'b0),
      .A_BIST_WEN(1'b0),
      .A_BIST_REN(1'b0),
      .A_BIST_ADDR(6'd0),
      .A_BIST_DIN(22'd0),
      .A_BIST_BM(22'd0),
      .B_CLK(clk),
      .B_MEN(read_port_enable),
      .B_WEN(1'b0),
      .B_REN(read_port_enable),
      .B_ADDR(read_address),
      .B_DIN(22'd0),
      .B_DLY(1'b1),
      .B_DOUT(read_word),
      .B_BM(22'd0),
      .B_BIST_CLK(1'b0),
      .B_BIST_EN(1'b0),
      .B_BIST_MEN(1'b0),
      .B_BIST_WEN(1'b0),
      .B_BIST_REN(1'b0),
      .B_BIST_ADDR(6'd0),
      .B_BIST_DIN(22'd0),
      .B_BIST_BM(22'd0)
  );
`else
  reg [15:0] read_word;
  reg [15:0] words [0:63];
  assign data_out = read_word;

  // Match IHP 2P macro phase: falling-edge write, rising-edge read.
  always @(negedge clk) begin
    if (write_enable) words[write_address] <= data_in;
  end
  always @(posedge clk) begin
    if (read_port_enable) read_word <= words[read_address];
  end
`endif
endmodule

`default_nettype wire
