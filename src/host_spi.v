/*
 * Copyright (c) 2026 Ivan
 * SPDX-License-Identifier: Apache-2.0
 */
`default_nettype none
// Oversampled mode-0 serial register port. Require >=8 core clocks per SCK half-period.
module host_spi (
    input wire clk,
    rst_n,
    sck,
    cs_n,
    mosi,
    output reg miso,
    output reg wr_en,
    output reg [6:0] address,
    output reg [7:0] wr_data,
    input wire [7:0] rd_data
);
  reg [2:0] sck_sync, cs_sync;
  reg [1:0] mosi_sync;
  reg [2:0] bits;
  reg [7:0] rx, tx;
  reg header, reading;
  wire rise = sck_sync[1] && !sck_sync[2];
  wire fall = !sck_sync[1] && sck_sync[2];
  wire [7:0] received = {rx[6:0], mosi_sync[1]};
  always @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      sck_sync <= 0;
      cs_sync <= 7;
      mosi_sync <= 0;
      miso <= 0;
      wr_en <= 0;
      address <= 0;
      wr_data <= 0;
      bits <= 0;
      rx <= 0;
      tx <= 0;
      header <= 1;
      reading <= 0;
    end else begin
      sck_sync <= {sck_sync[1:0], sck};
      cs_sync <= {cs_sync[1:0], cs_n};
      mosi_sync <= {mosi_sync[0], mosi};
      wr_en <= 0;
      if (cs_sync[1]) begin
        header <= 1;
        reading <= 0;
        bits <= 0;
        rx <= 0;
        tx <= 0;
        miso <= 0;
      end else begin
        if (rise) begin
          rx   <= received;
          bits <= bits + 1'b1;
          if (bits == 7) begin
            if (header) begin
              address <= received[6:0];
              reading <= received[7];
              header  <= 0;
            end else begin
              if (!reading) begin
                wr_en   <= 1;
                wr_data <= received;
              end else address <= address + 1'b1;
            end
          end
        end
        if (fall && !header && reading) begin
          if (bits == 0) begin
            tx   <= rd_data;
            miso <= rd_data[7];
          end else begin
            tx   <= {tx[6:0], 1'b0};
            miso <= tx[6];
          end
        end
      end
    end
  end
endmodule
