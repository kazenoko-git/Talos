/*
 * Copyright (c) 2026 Ivan
 * SPDX-License-Identifier: Apache-2.0
 */
`default_nettype none
module talos_spiking_core #(
    parameter integer NEURONS = 32,
    FANIN = 8,
    RAM_HALF_PERIOD = 2,
    CACHE_NEURONS = 0,
    RAM_QUAD = 0
) (
    input wire clk,
    rst_n,
    host_sck,
    host_cs_n,
    host_mosi,
    output wire host_miso,
    irq,
    busy,
    output wire ram_sck,
    ram_cs_n,
    ram_mosi,
    output wire [3:0] ram_qout,
    ram_qoe,
    input wire [3:0] ram_qin,
    input wire ram_miso
);
  wire wr_en;
  wire [6:0] address;
  wire [7:0] wr_data;
  reg [7:0] rd_data;
  reg [15:0] input_frame;
  reg [16:0] host_addr;
  reg [7:0] host_data, host_read_data;
  reg host_pending, host_wait, host_write, transfer_ready, command_error;
  wire engine_busy, state_valid, result_valid;
  wire [3:0] engine_error;
  wire [15:0] sequence_id;
  wire [NEURONS-1:0] spikes;
  wire e_valid, e_write, e_more;
  wire [16:0] e_addr;
  wire [ 7:0] e_data;
  wire m_ready, m_done;
  wire [7:0] m_data;
  // Decode the header early to shorten the command path.
  reg  [7:0] write_select;
  always @(posedge clk or negedge rst_n) begin
    if (!rst_n) write_select <= 0;
    else
      write_select <= {
        address == 7'h24,
        address == 7'h23,
        address == 7'h22,
        address == 7'h21,
        address == 7'h20,
        address == 7'h02,
        address == 7'h01,
        address == 7'h00
      };
  end
  wire ctrl = wr_en && write_select[0];
  wire legal_ctrl = wr_data == 1 || wr_data == 2 || wr_data == 4 || wr_data == 8;
  wire abort_cmd = ctrl && legal_ctrl && wr_data[2];
  wire port_free = !engine_busy && !host_pending && !host_wait;
  wire start_cmd = ctrl && legal_ctrl && wr_data[0] && port_free && !result_valid;
  wire clear_cmd = ctrl && legal_ctrl && wr_data[1] && port_free;
  reg  previous_engine_busy;
  wire cancel = abort_cmd || (previous_engine_busy && !engine_busy && engine_error != 0);
  wire host_owner = host_pending || host_wait;
  assign busy = engine_busy || host_owner;
  assign irq  = result_valid || engine_error != 0 || command_error || transfer_ready;
  host_spi u_host (
      .clk(clk),
      .rst_n(rst_n),
      .sck(host_sck),
      .cs_n(host_cs_n),
      .mosi(host_mosi),
      .miso(host_miso),
      .wr_en(wr_en),
      .address(address),
      .wr_data(wr_data),
      .rd_data(rd_data)
  );
  spiking_engine #(
      .NEURONS(NEURONS),
      .FANIN(FANIN),
      .CACHE_NEURONS(CACHE_NEURONS)
  ) u_engine (
      .clk(clk),
      .rst_n(rst_n),
      .start(start_cmd),
      .clear_state(clear_cmd),
      .abort(abort_cmd),
      .invalidate_config(host_pending && m_ready && host_write && host_addr<NEURONS*(FANIN+8)),
      .ack(ctrl && legal_ctrl && wr_data[3]),
      .events(input_frame),
      .busy(engine_busy),
      .state_valid(state_valid),
      .result_valid(result_valid),
      .error(engine_error),
      .sequence_id(sequence_id),
      .spikes(spikes),
      .mem_valid(e_valid),
      .mem_write(e_write),
      .mem_more(e_more),
      .mem_addr(e_addr),
      .mem_wdata(e_data),
      .mem_ready(m_ready && !host_owner),
      .mem_done(m_done && !host_owner),
      .mem_error(1'b0),
      .mem_rdata(m_data)
  );
  generate
    if (RAM_QUAD) begin : quad_memory
      assign ram_mosi = 1'b0;
      sqi_ram #(
          .HALF_PERIOD(RAM_HALF_PERIOD)
      ) u_ram (
          .clk(clk),
          .rst_n(rst_n),
          .cancel(cancel),
          .req_valid(host_owner ? host_pending : e_valid),
          .req_write(host_owner ? host_write : e_write),
          .req_more(!host_owner && e_more),
          .req_addr(host_owner ? host_addr : e_addr),
          .req_data(host_owner ? host_data : e_data),
          .req_ready(m_ready),
          .done(m_done),
          .read_data(m_data),
          .ram_sck(ram_sck),
          .ram_cs_n(ram_cs_n),
          .sio_out(ram_qout),
          .sio_oe(ram_qoe),
          .sio_in(ram_qin)
      );
    end else begin : single_memory
      assign ram_qout = 4'b0;
      assign ram_qoe  = 4'b0;
      spi_ram #(
          .HALF_PERIOD(RAM_HALF_PERIOD)
      ) u_ram (
          .clk(clk),
          .rst_n(rst_n),
          .cancel(cancel),
          .req_valid(host_owner ? host_pending : e_valid),
          .req_write(host_owner ? host_write : e_write),
          .req_more(!host_owner && e_more),
          .req_addr(host_owner ? host_addr : e_addr),
          .req_data(host_owner ? host_data : e_data),
          .req_ready(m_ready),
          .done(m_done),
          .read_data(m_data),
          .ram_sck(ram_sck),
          .ram_cs_n(ram_cs_n),
          .ram_mosi(ram_mosi),
          .ram_miso(ram_miso)
      );
    end
  endgenerate
  wire [63:0] padded_spikes = {{(64 - NEURONS) {1'b0}}, spikes};
  always @(*) begin
    rd_data = 0;
    case (address)
      0:
      rd_data = {
        1'b0,
        (engine_error != 0),
        command_error,
        transfer_ready,
        result_valid,
        state_valid,
        host_owner,
        engine_busy
      };
      1: rd_data = input_frame[7:0];
      2: rd_data = input_frame[15:8];
      3: rd_data = {4'd0, engine_error};
      4: rd_data = sequence_id[7:0];
      5: rd_data = sequence_id[15:8];
      6: rd_data = NEURONS;
      7: rd_data = FANIN;
      8, 9, 10, 11, 12, 13, 14, 15: rd_data = padded_spikes[(address-8)*8+:8];
      7'h20: rd_data = host_addr[7:0];
      7'h21: rd_data = host_addr[15:8];
      7'h22: rd_data = {7'd0, host_addr[16]};
      7'h23: rd_data = host_read_data;
      7'h25: rd_data = 8'h21;  // protocol SNN-0x21
      default: rd_data = 0;
    endcase
  end
  always @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      previous_engine_busy <= 0;
      input_frame <= 0;
      host_addr <= 0;
      host_data <= 0;
      host_read_data <= 0;
      host_pending <= 0;
      host_wait <= 0;
      host_write <= 0;
      transfer_ready <= 0;
      command_error <= 0;
    end else begin
      previous_engine_busy <= engine_busy;
      if (ctrl && legal_ctrl && wr_data[3]) begin
        transfer_ready <= 0;
        command_error  <= 0;
      end
      if (clear_cmd) begin
        transfer_ready <= 0;
        command_error  <= 0;
      end
      if (host_pending && m_ready) begin
        host_pending <= 0;
        host_wait <= 1;
      end
      if (host_wait && m_done) begin
        host_wait <= 0;
        host_read_data <= m_data;
        transfer_ready <= 1;
      end
      if (abort_cmd) begin
        host_pending <= 0;
        host_wait <= 0;
        transfer_ready <= 0;
      end
      if (wr_en) begin
        case (1'b1)
          write_select[0]: begin
            if((wr_data[0] && (!port_free || result_valid)) || (wr_data[1] && !port_free) ||
         !legal_ctrl)
              command_error <= 1;
          end
          write_select[1]:
          if (!busy) input_frame[7:0] <= wr_data;
          else command_error <= 1;
          write_select[2]:
          if (!busy) input_frame[15:8] <= wr_data;
          else command_error <= 1;
          write_select[3]:
          if (port_free) host_addr[7:0] <= wr_data;
          else command_error <= 1;
          write_select[4]:
          if (port_free) host_addr[15:8] <= wr_data;
          else command_error <= 1;
          write_select[5]:
          if (port_free && wr_data[7:1] == 0) host_addr[16] <= wr_data[0];
          else command_error <= 1;
          write_select[6]:
          if (port_free) host_data <= wr_data;
          else command_error <= 1;
          write_select[7]: begin
            if(port_free && !result_valid && engine_error==0 && (wr_data==1 || wr_data==2)) begin
              host_pending <= 1;
              host_write <= wr_data == 2;
              transfer_ready <= 0;
            end else command_error <= 1;
          end
          default: command_error <= 1;
        endcase
      end
    end
  end
endmodule
