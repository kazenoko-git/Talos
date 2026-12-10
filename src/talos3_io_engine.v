/*
 * Copyright (c) 2026 Ivan
 * SPDX-License-Identifier: Apache-2.0
 */
`default_nettype none

// Cycle-timed programmable I/O engine bridging external pins to the 256-neuron SNN.
module talos3_io_engine (
    input wire clk,
    input wire rst_n,
    input wire io_reset,
    input wire proto_start,
    input wire ack_state,
    input wire cfg_wr_en,
    input wire [3:0] cfg_wr_addr,
    input wire [7:0] cfg_wr_data,
    output wire [7:0] cfg_rd_data,
    input wire loader_cfg_wr,
    input wire [3:0] loader_cfg_addr,
    input wire [7:0] loader_cfg_data,
    input wire tx_data_wr,
    input wire [7:0] tx_data_wdata,
    input wire tx_hold_wr,
    input wire [7:0] tx_hold_wdata,
    output reg [7:0] tx_data,
    output reg [7:0] rx_data,
    input wire [15:0] host_events,
    input wire manual_step_req,
    input wire step_busy,
    input wire step_done,
    input wire [15:0] act_spikes,
    output reg step_start,
    output reg [15:0] step_events,
    output wire [7:0] io_status,
    output reg proto_done_pulse,
    input wire [6:0] pins_in_raw,
    output wire [6:0] pin_in_sync,
    output wire [6:0] pin_out_live,
    output wire [4:0] uo_pins,
    output wire [1:0] uio_pins_out,
    output wire [1:0] uio_pins_oe
);
  reg [7:0] io_cfg [0:15];

  wire io_enable = io_cfg[0][0];
  wire step_on_t0 = io_cfg[0][1];
  wire step_on_t1 = io_cfg[0][2];
  wire step_on_edge = io_cfg[0][3];
  wire msb_first = io_cfg[0][4];
  wire [1:0] rx_sample_idx = io_cfg[0][6:5];
  wire host_ev_override = io_cfg[0][7];

  wire [15:0] t0_period = {io_cfg[2], io_cfg[1]};
  wire [15:0] t0_phase = {io_cfg[4], io_cfg[3]};
  wire [15:0] t1_period = {io_cfg[6], io_cfg[5]};
  wire [15:0] slot_cfg = {io_cfg[8], io_cfg[7]};
  wire [6:0] pin_init_val = io_cfg[9][6:0];
  wire [1:0] od_mask = io_cfg[10][1:0];
  wire [15:0] sample_sel = {io_cfg[12], io_cfg[11]};
  wire [3:0] arm_t0_on_edge = io_cfg[15][7:4];

  wire [2:0] ev_pin [0:3];
  wire [1:0] ev_mode [0:3];
  assign ev_pin[0] = io_cfg[13][2:0];
  assign ev_pin[1] = io_cfg[13][5:3];
  assign ev_mode[0] = io_cfg[13][7:6];
  assign ev_pin[2] = io_cfg[14][2:0];
  assign ev_pin[3] = io_cfg[14][5:3];
  assign ev_mode[1] = io_cfg[14][7:6];
  assign ev_mode[2] = io_cfg[15][1:0];
  assign ev_mode[3] = io_cfg[15][3:2];

  assign cfg_rd_data = io_cfg[cfg_wr_addr];

  // Two-stage synchronizer plus previous-cycle state for edge detection.
  reg [6:0] in_meta, in_sync, in_prev;
  assign pin_in_sync = in_sync;

  wire [3:0] edge_hit;
  for (genvar e = 0; e < 4; e = e + 1) begin : edges
    wire cur_bit = (ev_pin[e] < 3'd7) ? in_sync[ev_pin[e]] : 1'b0;
    wire prv_bit = (ev_pin[e] < 3'd7) ? in_prev[ev_pin[e]] : 1'b0;
    wire rise_hit = !prv_bit && cur_bit;
    wire fall_hit = prv_bit && !cur_bit;
    assign edge_hit[e] = io_enable && (
        (ev_mode[e] == 2'd1) ? rise_hit :
        (ev_mode[e] == 2'd2) ? fall_hit :
        (ev_mode[e] == 2'd3) ? (rise_hit || fall_hit) : 1'b0
    );
  end

  wire [3:0] live_samples;
  for (genvar c = 0; c < 4; c = c + 1) begin : sampler
    wire [2:0] sel_pin = sample_sel[4*c+:3];
    wire sel_inv = sample_sel[4*c+3];
    wire raw_val = (sel_pin < 3'd7) ? in_sync[sel_pin] : 1'b0;
    assign live_samples[c] = sel_inv ? !raw_val : raw_val;
  end

  reg [6:0] live_out, pending_out;
  reg [3:0] pin_sampled, edge_ev;
  reg t0_active, t1_active, t0_ev, t1_ev;
  reg [15:0] t0_cnt, t1_cnt;
  reg [7:0] tx_shift, tx_hold, rx_shift;
  reg [3:0] tx_rem;
  reg tx_hold_valid, rx_valid, proto_go, proto_done, proto_err;
  reg pending_auto_step, init_sync_req;

  wire tx_active = (tx_rem != 4'd0);
  wire tx_bit = msb_first ? tx_shift[7] : tx_shift[0];
  wire rx_sample_bit = pin_sampled[rx_sample_idx];
  wire [7:0] next_rx_shift = msb_first ? {rx_shift[6:0], rx_sample_bit} :
                                         {rx_sample_bit, rx_shift[7:1]};

  wire t0_tick = io_enable && t0_active && (t0_cnt == 16'd1);
  wire t1_tick = io_enable && t1_active && (t1_cnt == 16'd1);

  // Compute combined action updates across the four output slots.
  reg [6:0] imm_out, pend_next;
  reg [6:0] t0_live_next;
  integer s;
  reg [2:0] s_pin;
  reg s_align;
  reg [1:0] s_op;

  always @* begin
    imm_out = live_out;
    pend_next = pending_out;
    for (s = 0; s < 4; s = s + 1) begin
      s_pin = slot_cfg[4*s+:3];
      s_align = slot_cfg[4*s+3];
      s_op = act_spikes[2*s+:2];
      if (s_pin < 3'd7 && s_op != 2'b00) begin
        if (s_align) begin
          case (s_op)
            2'b01: pend_next[s_pin] = 1'b0;
            2'b10: pend_next[s_pin] = 1'b1;
            2'b11: pend_next[s_pin] = !pend_next[s_pin];
            default: ;
          endcase
        end else begin
          case (s_op)
            2'b01: imm_out[s_pin] = 1'b0;
            2'b10: imm_out[s_pin] = 1'b1;
            2'b11: imm_out[s_pin] = !imm_out[s_pin];
            default: ;
          endcase
        end
      end
    end

    t0_live_next = live_out;
    for (s = 0; s < 4; s = s + 1) begin
      s_pin = slot_cfg[4*s+:3];
      s_align = slot_cfg[4*s+3];
      if (s_pin < 3'd7 && s_align) begin
        t0_live_next[s_pin] = pending_out[s_pin];
      end
    end
  end

  // Include same-cycle tick, edge, sample, and proto_start updates before step_events latches.
  wire [3:0] step_pin_sampled = (t0_tick || manual_step_req) ? live_samples : pin_sampled;
  wire [3:0] step_edge_ev = edge_ev | edge_hit;
  wire step_t0_ev = t0_ev | t0_tick;
  wire step_t1_ev = t1_ev | t1_tick;
  wire step_proto_go = proto_go | proto_start;
  wire step_rx_valid = proto_start ? 1'b0 : rx_valid;

  wire [15:0] live_events = {
      in_sync[6],
      in_sync[5],
      step_rx_valid,
      step_proto_go,
      tx_active,
      tx_bit,
      step_t1_ev,
      step_t0_ev,
      step_edge_ev,
      step_pin_sampled
  };
  wire [15:0] selected_events = host_ev_override ? host_events : live_events;

  wire auto_trig = (t0_tick && step_on_t0) || (t1_tick && step_on_t1) ||
                   ((|edge_hit) && step_on_edge);
  wire start_allowed = !step_busy && !step_start;

  assign io_status = {t1_active, t0_active, proto_err, proto_done,
                      proto_go, rx_valid, tx_active, io_enable};
  assign pin_out_live = live_out;
  assign uo_pins = io_enable ? live_out[4:0] : 5'd0;

  // uio[7:6] drive pins [6:5]; open-drain mode pulls low cleanly or floats high.
  for (genvar k = 0; k < 2; k = k + 1) begin : bidir_drv
    assign uio_pins_out[k] = io_enable ? (od_mask[k] ? 1'b0 : live_out[5+k]) : 1'b0;
    assign uio_pins_oe[k]  = io_enable ? (od_mask[k] ? !live_out[5+k] : 1'b1) : 1'b0;
  end

  integer idx;
  always @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      for (idx = 0; idx < 16; idx = idx + 1) io_cfg[idx] <= 8'd0;
      in_meta <= 7'd0;
      in_sync <= 7'd0;
      in_prev <= 7'd0;
      live_out <= 7'd0;
      pending_out <= 7'd0;
      pin_sampled <= 4'd0;
      edge_ev <= 4'd0;
      t0_active <= 1'b0;
      t1_active <= 1'b0;
      t0_ev <= 1'b0;
      t1_ev <= 1'b0;
      t0_cnt <= 16'd0;
      t1_cnt <= 16'd0;
      tx_data <= 8'd0;
      tx_shift <= 8'd0;
      tx_hold <= 8'd0;
      tx_hold_valid <= 1'b0;
      tx_rem <= 4'd0;
      rx_data <= 8'd0;
      rx_shift <= 8'd0;
      rx_valid <= 1'b0;
      proto_go <= 1'b0;
      proto_done <= 1'b0;
      proto_err <= 1'b0;
      step_start <= 1'b0;
      step_events <= 16'd0;
      pending_auto_step <= 1'b0;
      proto_done_pulse <= 1'b0;
      init_sync_req <= 1'b0;
    end else begin
      in_meta <= pins_in_raw;
      in_sync <= in_meta;
      in_prev <= in_sync;
      step_start <= 1'b0;
      proto_done_pulse <= 1'b0;
      init_sync_req <= 1'b0;

      if (loader_cfg_wr) begin
        io_cfg[loader_cfg_addr] <= loader_cfg_data;
        if (loader_cfg_addr == 4'd15) init_sync_req <= 1'b1;
      end else if (cfg_wr_en) begin
        io_cfg[cfg_wr_addr] <= cfg_wr_data;
        if (cfg_wr_addr == 4'd0 && cfg_wr_data[0] && !io_enable) init_sync_req <= 1'b1;
        if (cfg_wr_addr == 4'd9 && !proto_go && !t0_active) init_sync_req <= 1'b1;
      end

      if (ack_state) begin
        proto_done <= 1'b0;
        proto_err <= 1'b0;
      end

      if (io_reset || init_sync_req) begin
        live_out <= (cfg_wr_en && cfg_wr_addr == 4'd9) ? cfg_wr_data[6:0] : pin_init_val;
        pending_out <= (cfg_wr_en && cfg_wr_addr == 4'd9) ? cfg_wr_data[6:0] : pin_init_val;
      end

      if (io_reset) begin
        t0_active <= 1'b0;
        t1_active <= 1'b0;
        t0_cnt <= 16'd0;
        t1_cnt <= 16'd0;
        edge_ev <= 4'd0;
        t0_ev <= 1'b0;
        t1_ev <= 1'b0;
        tx_rem <= 4'd0;
        tx_hold_valid <= 1'b0;
        rx_valid <= 1'b0;
        proto_go <= 1'b0;
        proto_done <= 1'b0;
        proto_err <= 1'b0;
        pending_auto_step <= 1'b0;
        pin_sampled <= live_samples;
      end else begin
        if (tx_data_wr) begin
          tx_data <= tx_data_wdata;
          tx_shift <= tx_data_wdata;
          tx_rem <= 4'd8;
        end
        if (tx_hold_wr) begin
          tx_hold <= tx_hold_wdata;
          tx_hold_valid <= 1'b1;
        end

        if (proto_start) begin
          proto_go <= 1'b1;
          proto_done <= 1'b0;
          proto_err <= 1'b0;
          rx_valid <= 1'b0;
        end

        // Timer 0 countdown, reload, edge arming, and aligned output commit.
        if (t0_tick) begin
          live_out <= t0_live_next;
          pin_sampled <= live_samples;
          t0_cnt <= (t0_period != 16'd0) ? t0_period : 16'd1;
        end else if (io_enable && t0_active) begin
          t0_cnt <= t0_cnt - 1'b1;
        end else if (!t0_active && |(edge_hit & arm_t0_on_edge) &&
                     (t0_phase != 16'd0 || t0_period != 16'd0)) begin
          t0_active <= 1'b1;
          t0_cnt <= (t0_phase != 16'd0) ? t0_phase : t0_period;
        end

        // Timer 1 one-shot timeout countdown.
        if (t1_tick) begin
          t1_active <= 1'b0;
          t1_cnt <= 16'd0;
        end else if (io_enable && t1_active) begin
          t1_cnt <= t1_cnt - 1'b1;
        end

        // Apply SNN step retirement actions.
        if (step_done) begin
          if (io_enable) begin
            live_out <= imm_out;
            pending_out <= pend_next;
          end
          if (act_spikes[9]) begin
            t0_active <= 1'b0;
            t0_cnt <= 16'd0;
          end else if (act_spikes[8] && (t0_phase != 16'd0 || t0_period != 16'd0)) begin
            t0_active <= 1'b1;
            t0_cnt <= (t0_phase != 16'd0) ? t0_phase : t0_period;
          end
          if (act_spikes[15] && (t1_period != 16'd0)) begin
            t1_active <= 1'b1;
            t1_cnt <= t1_period;
          end
          if (act_spikes[10]) begin
            if (tx_active) begin
              tx_shift <= msb_first ? {tx_shift[6:0], 1'b0} : {1'b0, tx_shift[7:1]};
              tx_rem <= tx_rem - 1'b1;
            end else if (tx_hold_valid) begin
              // Reload held byte when TX_SHIFT pulses between multi-byte phases.
              tx_shift <= tx_hold;
              tx_rem <= 4'd8;
              tx_hold_valid <= 1'b0;
            end
          end
          if (act_spikes[11]) rx_shift <= next_rx_shift;
          if (act_spikes[12]) begin
            rx_data <= act_spikes[11] ? next_rx_shift : rx_shift;
            rx_valid <= 1'b1;
          end
          if (act_spikes[13]) begin
            proto_go <= 1'b0;
            proto_done <= 1'b1;
            proto_done_pulse <= 1'b1;
          end
          if (act_spikes[14]) begin
            proto_err <= 1'b1;
          end
        end

        // Step scheduler and sticky event capture.
        if (start_allowed && (manual_step_req || proto_start || auto_trig || pending_auto_step)) begin
          step_start <= 1'b1;
          step_events <= selected_events;
          pending_auto_step <= 1'b0;
          edge_ev <= edge_hit;
          t0_ev <= t0_tick;
          t1_ev <= t1_tick;
          if (manual_step_req && !t0_tick) pin_sampled <= live_samples;
        end else begin
          if (auto_trig || proto_start || manual_step_req) pending_auto_step <= 1'b1;
          edge_ev <= edge_ev | edge_hit;
          t0_ev <= t0_ev | t0_tick;
          t1_ev <= t1_ev | t1_tick;
        end
      end
    end
  end
endmodule

`default_nettype wire
