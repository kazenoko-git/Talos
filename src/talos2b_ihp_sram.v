/*
 * Copyright (c) 2026 Ivan
 * SPDX-License-Identifier: Apache-2.0
 */
`default_nettype none

module talos2b_ihp_config_bank (
    input wire clk,
    input wire enable,
    input wire write_enable,
    input wire [5:0] address,
    input wire [119:0] data_in,
    output wire [119:0] data_out
);
  `ifdef TALOS2B_COMPACT_MODEL
  localparam integer WORDS_PER_ROW = 1;
  wire [63:0] read_word;
  // Model fields keep their original meaning. Expand and sign-extend them on read.
  wire [63:0] write_word = {data_in[87:56], data_in[50:48], data_in[47:39],
                            data_in[35:32], data_in[23:16], data_in[7:0]};
  assign data_out = {32'd0, read_word[63:32], 5'd0, read_word[31:29],
                     read_word[28:20], 3'd0, read_word[19:16],
                     {8{read_word[15]}}, read_word[15:8], 8'd0, read_word[7:0]};
  `else
  localparam integer WORDS_PER_ROW = 2;
  wire [127:0] read_word;
  wire [127:0] write_word = {8'd0, data_in};
  assign data_out = read_word[119:0];
  `endif

  for (genvar word = 0; word < WORDS_PER_ROW; word = word + 1) begin : config_word
    RM_IHPSG13_1P_64x64_c2_bm_bist sram (
        .A_CLK(clk), .A_MEN(enable), .A_WEN(write_enable),
        .A_REN(enable && !write_enable), .A_ADDR(address),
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
