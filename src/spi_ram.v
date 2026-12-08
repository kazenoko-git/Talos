/*
 * Copyright (c) 2026 Ivan
 * SPDX-License-Identifier: Apache-2.0
 */
`default_nettype none
// Mode-0 SRAM; req_more keeps CS low for the next sequential byte.
module spi_ram #(
    parameter integer HALF_PERIOD = 2
) (
    input wire clk,
    rst_n,
    cancel,
    input wire req_valid,
    req_write,
    req_more,
    input wire [16:0] req_addr,
    input wire [7:0] req_data,
    output wire req_ready,
    output reg done,
    output reg [7:0] read_data,
    output reg ram_sck,
    ram_cs_n,
    ram_mosi,
    input wire ram_miso
);
  localparam integer DW = (HALF_PERIOD < 2) ? 1 : $clog2(HALF_PERIOD);
  reg active, initialized, keep_selected;
  reg [39:0] transmit;
  reg [7:0] receive;
  reg [5:0] bit_idx;
  reg [DW-1:0] divider;
  assign req_ready = initialized && !active;
  always @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      active <= 0;
      initialized <= 0;
      keep_selected <= 0;
      done <= 0;
      read_data <= 0;
      ram_sck <= 0;
      ram_cs_n <= 1;
      ram_mosi <= 0;
      transmit <= 0;
      receive <= 0;
      bit_idx <= 0;
      divider <= 0;
    end else if (cancel) begin
      active <= 0;
      done <= 0;
      ram_sck <= 0;
      ram_cs_n <= 1;
      ram_mosi <= 0;
      divider <= 0;
    end else begin
      done <= 0;
      if (!active) begin
        if (!initialized) begin
          // WRMR (01), sequential mode (40), MSB first.
          transmit <= 40'h0140000000;
          bit_idx <= 15;
          ram_mosi <= 0;
          ram_cs_n <= 0;
          active <= 1;
          keep_selected <= 0;
          divider <= 0;
        end else if (req_valid) begin
          if (ram_cs_n) begin
            transmit <= {req_write ? 8'h02 : 8'h03, 7'd0, req_addr, req_data};
            bit_idx  <= 39;
            ram_mosi <= 0;
          end else begin
            transmit <= {req_data, 32'd0};
            bit_idx  <= 7;
            ram_mosi <= req_data[7];
          end
          ram_cs_n <= 0;
          ram_sck <= 0;
          active <= 1;
          keep_selected <= req_more;
          receive <= 0;
          divider <= 0;
        end
      end else if (divider == HALF_PERIOD - 1) begin
        divider <= 0;
        if (!ram_sck) begin
          ram_sck <= 1;
          receive <= {receive[6:0], ram_miso};
        end else begin
          ram_sck <= 0;
          if (bit_idx == 0) begin
            active   <= 0;
            ram_cs_n <= !keep_selected;
            ram_mosi <= 0;
            if (initialized) begin
              done <= 1;
              read_data <= receive;
            end else initialized <= 1;
          end else begin
            bit_idx  <= bit_idx - 1'b1;
            transmit <= {transmit[38:0], 1'b0};
            ram_mosi <= transmit[38];
          end
        end
      end else divider <= divider + 1'b1;
    end
  end
endmodule

// 23LC1024 SQI. Command, address, and data are all four bits wide after EQIO.
module sqi_ram #(
    parameter integer HALF_PERIOD = 2,
    parameter CONTINUOUS_READ = 0
) (
    input wire clk,
    rst_n,
    cancel,
    req_valid,
    req_write,
    req_more,
    input wire [16:0] req_addr,
    input wire [7:0] req_data,
    output wire req_ready,
    output reg done,
    output reg [7:0] read_data,
    output reg ram_sck,
    ram_cs_n,
    output wire [3:0] sio_out,
    sio_oe,
    input wire [3:0] sio_in
);
  localparam integer DIV_WIDTH = (HALF_PERIOD < 2) ? 1 : $clog2(HALF_PERIOD);
  localparam [1:0] RESET_IO = 0, SET_MODE = 1, ENTER_QUAD = 2, READY = 3;
  reg [1:0] startup;
  reg active, more, reading;
  reg [39:0] transmit;
  reg [3:0] remaining;
  reg [DIV_WIDTH-1:0] divider;
  reg [3:0] first_nibble;
  wire quad = startup == RESET_IO || startup == READY;
  // Continuous reads sample req_more at each byte boundary. The other
  // clients still latch it with req_valid and request each byte individually.
  wire continue_read = CONTINUOUS_READ && startup == READY && reading && req_more;
  assign req_ready = startup == READY && !active;
  assign sio_out = quad ? transmit[39:36] : {3'b111, transmit[39]};
  // Release after the low address nibble. The read has two dummy clocks.
  assign sio_oe=ram_cs_n ? 4'b0000 :
               !quad ? 4'b1101 :
               reading && remaining<=4 ? 4'b0000 : 4'b1111;

  always @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      startup <= RESET_IO;
      active <= 0;
      more <= 0;
      reading <= 0;
      transmit <= 0;
      remaining <= 0;
      divider <= 0;
      first_nibble <= 0;
      done <= 0;
      read_data <= 0;
      ram_sck <= 0;
      ram_cs_n <= 1;
    end else if (cancel) begin
      if (startup != READY) startup <= RESET_IO;
      active <= 0;
      done <= 0;
      ram_sck <= 0;
      ram_cs_n <= 1;
      divider <= 0;
    end else begin
      done <= 0;
      if (!active) begin
        if (startup != READY || req_valid) begin
          active <= 1;
          ram_cs_n <= 0;
          divider <= 0;
          more <= startup == READY && req_more;
          reading <= startup == READY && !req_write;
          case (startup)
            // In SPI this is an incomplete opcode and CS discards it.
            RESET_IO: begin
              transmit  <= 40'hff00000000;
              remaining <= 2;
            end
            SET_MODE: begin
              transmit  <= 40'h0140000000;
              remaining <= 16 - 1;
            end
            ENTER_QUAD: begin
              transmit  <= 40'h3800000000;
              remaining <= 7;
            end
            READY: begin
              if (!ram_cs_n) begin
                transmit  <= {req_data, 32'd0};
                remaining <= 2;
              end else begin
                transmit  <= {req_write ? 8'h02 : 8'h03, 7'd0, req_addr, req_data};
                remaining <= req_write ? 10 : 12;
              end
            end
          endcase
        end
      end else if (divider == HALF_PERIOD - 1) begin
        divider <= 0;
        if (!ram_sck) begin
          ram_sck <= 1;
          if (reading && remaining == 2) first_nibble <= sio_in;
          if (reading && remaining == 1) read_data <= {first_nibble, sio_in};
        end else begin
          ram_sck <= 0;
          if (remaining == (quad ? 1 : 0)) begin
            if (continue_read) begin
              remaining <= 2;
            end else begin
              active <= 0;
              ram_cs_n <= CONTINUOUS_READ && reading ? 1'b1 : !more;
            end
            if (startup == READY) done <= 1;
            else startup <= startup + 1'b1;
          end else begin
            remaining <= remaining - 1'b1;
            transmit  <= quad ? {transmit[35:0], 4'd0} : {transmit[38:0], 1'b0};
          end
        end
      end else divider <= divider + 1'b1;
    end
  end
endmodule
