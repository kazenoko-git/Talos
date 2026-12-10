/*
 * Copyright (c) 2026 Ivan
 * SPDX-License-Identifier: Apache-2.0
 */
`default_nettype none

// Black-box SRAM macro declarations for LibreLane synthesis and Verilator lint.
`ifdef TALOS3_IHP_SRAM
`ifndef SIM
/* verilator lint_off UNDRIVEN */
/* verilator lint_off UNUSEDSIGNAL */
(* blackbox *)
module RM_IHPSG13_1P_64x64_c2_bm_bist (
    input  wire        A_CLK,
    input  wire        A_MEN,
    input  wire        A_WEN,
    input  wire        A_REN,
    input  wire [5:0]  A_ADDR,
    input  wire [63:0] A_DIN,
    input  wire        A_DLY,
    output wire [63:0] A_DOUT,
    input  wire [63:0] A_BM,
    input  wire        A_BIST_CLK,
    input  wire        A_BIST_EN,
    input  wire        A_BIST_MEN,
    input  wire        A_BIST_WEN,
    input  wire        A_BIST_REN,
    input  wire [5:0]  A_BIST_ADDR,
    input  wire [63:0] A_BIST_DIN,
    input  wire [63:0] A_BIST_BM
);
endmodule

(* blackbox *)
module RM_IHPSG13_2P_64x22_c2_bm_bist (
    input  wire        A_CLK,
    input  wire        A_MEN,
    input  wire        A_WEN,
    input  wire        A_REN,
    input  wire [5:0]  A_ADDR,
    input  wire [21:0] A_DIN,
    input  wire        A_DLY,
    output wire [21:0] A_DOUT,
    input  wire [21:0] A_BM,
    input  wire        A_BIST_CLK,
    input  wire        A_BIST_EN,
    input  wire        A_BIST_MEN,
    input  wire        A_BIST_WEN,
    input  wire        A_BIST_REN,
    input  wire [5:0]  A_BIST_ADDR,
    input  wire [21:0] A_BIST_DIN,
    input  wire [21:0] A_BIST_BM,
    input  wire        B_CLK,
    input  wire        B_MEN,
    input  wire        B_WEN,
    input  wire        B_REN,
    input  wire [5:0]  B_ADDR,
    input  wire [21:0] B_DIN,
    input  wire        B_DLY,
    output wire [21:0] B_DOUT,
    input  wire [21:0] B_BM,
    input  wire        B_BIST_CLK,
    input  wire        B_BIST_EN,
    input  wire        B_BIST_MEN,
    input  wire        B_BIST_WEN,
    input  wire        B_BIST_REN,
    input  wire [5:0]  B_BIST_ADDR,
    input  wire [21:0] B_BIST_DIN,
    input  wire [21:0] B_BIST_BM
);
endmodule
/* verilator lint_on UNUSEDSIGNAL */
/* verilator lint_on UNDRIVEN */
`endif
`endif

`default_nettype wire
