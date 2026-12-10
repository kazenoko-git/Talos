"""Verify all Talos 3 protocol SNNs against Talos3ReferenceOracle before RTL simulation."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from software.talos3.compiler import Talos3Program, Talos3ReferenceOracle
from software.talos3.demos import (
    build_i2c_controller_demo,
    build_spi_master_demo,
    build_uart_rx_demo,
    build_uart_tx_demo,
)


def run_step_sim(prog: Talos3Program, tx_byte: int = 0, tx_hold: int = None, sample_fn=None):
    oracle = Talos3ReferenceOracle(prog)
    io = prog.io
    live_out = io.pin_init
    pend_out = io.pin_init
    t0_active = False
    tx_shift = tx_byte
    tx_rem = 8
    rx_shift = rx_data = rx_valid = 0
    proto_go = 1
    proto_done = proto_err = 0
    trace = []

    for tick in range(80):
        pin_sampled = sample_fn(tick, live_out) if sample_fn else 0
        tx_bit = ((tx_shift >> 7) & 1) if io.msb_first else (tx_shift & 1)
        events = (
            (pin_sampled & 0xF)
            | ((1 if tick > 0 else 0) << 8)
            | (tx_bit << 10)
            | ((1 if tx_rem > 0 else 0) << 11)
            | (proto_go << 12)
            | (rx_valid << 13)
        )
        spikes = oracle.step(events)
        act = sum((spikes[192 + i] << i) for i in range(16))
        for s in range(4):
            s_pin, s_align = io.slots[s]
            op = (act >> (2 * s)) & 0x3
            if s_pin < 7 and op:
                val = 0 if op == 1 else 1
                if s_align:
                    pend_out = (pend_out & ~(1 << s_pin)) | (val << s_pin)
                else:
                    live_out = (live_out & ~(1 << s_pin)) | (val << s_pin)
        if act & (1 << 9):
            t0_active = False
        elif act & (1 << 8):
            t0_active = True
        if act & (1 << 10):
            if tx_rem > 0:
                tx_shift = ((tx_shift << 1) & 0xFF) if io.msb_first else (tx_shift >> 1)
                tx_rem -= 1
            elif tx_hold is not None:
                tx_shift = tx_hold
                tx_rem = 8
                tx_hold = None
        if act & (1 << 11):
            b = pin_sampled & 1
            rx_shift = ((rx_shift << 1) | b) & 0xFF if io.msb_first else ((b << 7) | (rx_shift >> 1))
        if act & (1 << 12):
            rx_data = rx_shift
            rx_valid = 1
        if act & (1 << 13):
            proto_go = 0
            proto_done = 1
        if act & (1 << 14):
            proto_err = 1

        trace.append((tick, live_out, act))
        if t0_active:
            for s_pin, s_align in io.slots:
                if s_pin < 7 and s_align:
                    bit = (pend_out >> s_pin) & 1
                    live_out = (live_out & ~(1 << s_pin)) | (bit << s_pin)
        if proto_done or not t0_active:
            break
    return trace, rx_data, rx_valid, proto_done, proto_err


def test_uart_rx_oracle():
    prog = build_uart_rx_demo(100)
    byte = 0xA5
    bits = [0] + [(byte >> i) & 1 for i in range(8)] + [1]
    oracle = Talos3ReferenceOracle(prog)
    rx_shift = rx_data = done = err = 0
    for bit in bits:
        spikes = oracle.step(bit | (1 << 8))
        act = sum((spikes[192 + i] << i) for i in range(16))
        if act & (1 << 11):
            rx_shift = (bit << 7) | (rx_shift >> 1)
        if act & (1 << 12):
            rx_data = rx_shift
        done |= (act >> 13) & 1
        err |= (act >> 14) & 1
    assert done == 1 and err == 0 and rx_data == 0xA5, (done, err, hex(rx_data))

    oracle = Talos3ReferenceOracle(prog)
    spikes = oracle.step(1 | (1 << 8))
    act = sum((spikes[192 + i] << i) for i in range(16))
    assert (act & (1 << 9)) and not (act & (1 << 13)) and not (act & (1 << 14))

    oracle = Talos3ReferenceOracle(prog)
    done = err = 0
    for bit in [0] + [1] * 8 + [0]:
        spikes = oracle.step(bit | (1 << 8))
        act = sum((spikes[192 + i] << i) for i in range(16))
        done |= (act >> 13) & 1
        err |= (act >> 14) & 1
    assert done == 0 and err == 1
    print("PASS uart_rx oracle")


def test_uart_tx_oracle():
    prog = build_uart_tx_demo(100)
    trace, _, _, done, err = run_step_sim(prog, tx_byte=0x5A)
    tx_bits = [t[1] & 1 for t in trace[1:11]]
    expected = [0] + [(0x5A >> i) & 1 for i in range(8)] + [1]
    assert done == 1 and err == 0 and tx_bits == expected, (done, err, tx_bits, expected)
    print("PASS uart_tx oracle")


def test_spi_master_oracle():
    prog = build_spi_master_demo(60)
    slave_rx = 0x3C
    oracle = Talos3ReferenceOracle(prog)
    live = pend = prog.io.pin_init
    t0_active = False
    tx_shift, tx_rem = 0xD3, 8
    rx_shift = rx_data = mosi_cap = prev_sck = slave_idx = done = 0
    for _ in range(40):
        cs_n = live & 1
        miso = ((slave_rx >> (7 - slave_idx)) & 1) if (cs_n == 0 and slave_idx < 8) else 0
        tx_bit = (tx_shift >> 7) & 1
        spikes = oracle.step(miso | (tx_bit << 10) | ((1 if tx_rem > 0 else 0) << 11) | (1 << 12))
        act = sum((spikes[192 + i] << i) for i in range(16))
        for s in range(4):
            p, _ = prog.io.slots[s]
            op = (act >> (2 * s)) & 0x3
            if p < 7 and op:
                pend = (pend & ~(1 << p)) | ((0 if op == 1 else 1) << p)
        if act & (1 << 9):
            t0_active = False
        elif act & (1 << 8):
            t0_active = True
        if act & (1 << 11):
            rx_shift = ((rx_shift << 1) | miso) & 0xFF
        if act & (1 << 10) and tx_rem > 0:
            tx_shift = (tx_shift << 1) & 0xFF
            tx_rem -= 1
        if act & (1 << 12):
            rx_data = rx_shift
        if act & (1 << 13):
            done = 1
        if t0_active:
            live = pend
            new_sck = (live >> 1) & 1
            if prev_sck == 0 and new_sck == 1:
                mosi_cap = ((mosi_cap << 1) | ((live >> 2) & 1)) & 0xFF
            elif prev_sck == 1 and new_sck == 0:
                slave_idx += 1
            prev_sck = new_sck
        if done:
            break
    assert done == 1 and mosi_cap == 0xD3 and rx_data == 0x3C, (done, hex(mosi_cap), hex(rx_data))
    print("PASS spi_master oracle")


def _run_i2c_tx(ack_addr: bool, ack_data: bool):
    prog = build_i2c_controller_demo(60)
    oracle = Talos3ReferenceOracle(prog)
    live = pend = prog.io.pin_init
    t0_active = False
    tx_shift, tx_rem, tx_hold = 0xA0, 8, 0x57
    prev_scl, prev_sda = 1, 1
    in_frame = False
    bit_cnt = cur_byte = ack_count = 0
    bytes_rx = []
    saw_start = saw_stop = done = err = 0
    for _ in range(90):
        scl = (live >> 5) & 1
        sda_drv = (live >> 6) & 1
        # Target pulls SDA low during ACK clock if configured to ACK
        target_ack_low = in_frame and bit_cnt == 8 and (
            (ack_count == 0 and ack_addr) or (ack_count == 1 and ack_data)
        )
        sda = 0 if (sda_drv == 0 or target_ack_low) else 1
        if prev_scl == 1 and scl == 1 and prev_sda == 1 and sda == 0:
            saw_start += 1
            in_frame = True
            bit_cnt = cur_byte = 0
        elif prev_scl == 1 and scl == 1 and prev_sda == 0 and sda == 1:
            saw_stop += 1
            in_frame = False
        elif in_frame and prev_scl == 0 and scl == 1:
            if bit_cnt < 8:
                cur_byte = ((cur_byte << 1) | sda) & 0xFF
                bit_cnt += 1
            else:
                bit_cnt = 9
        elif in_frame and prev_scl == 1 and scl == 0 and bit_cnt == 9:
            bytes_rx.append(cur_byte)
            ack_count += 1
            bit_cnt = cur_byte = 0
        pin_sampled_now = prev_sda if (prev_scl == 1 and scl == 0) else sda
        prev_scl, prev_sda = scl, sda

        tx_bit = (tx_shift >> 7) & 1
        spikes = oracle.step(pin_sampled_now | (tx_bit << 10) | ((1 if tx_rem > 0 else 0) << 11) | (1 << 12))
        act = sum((spikes[192 + i] << i) for i in range(16))
        for s in range(4):
            p, _ = prog.io.slots[s]
            op = (act >> (2 * s)) & 0x3
            if p < 7 and op:
                pend = (pend & ~(1 << p)) | ((0 if op == 1 else 1) << p)
        if act & (1 << 9):
            t0_active = False
        elif act & (1 << 8):
            t0_active = True
        if act & (1 << 10):
            if tx_rem > 0:
                tx_shift = (tx_shift << 1) & 0xFF
                tx_rem -= 1
            elif tx_hold is not None:
                tx_shift = tx_hold
                tx_rem = 8
                tx_hold = None
        if act & (1 << 13):
            done = 1
        if act & (1 << 14):
            err = 1
        if t0_active:
            live = pend
        if done:
            break
    return saw_start, saw_stop, bytes_rx, done, err


def test_i2c_oracle():
    s, p, rx, d, e = _run_i2c_tx(True, True)
    assert s == 1 and p == 1 and rx == [0xA0, 0x57] and d == 1 and e == 0, (s, p, [hex(x) for x in rx], d, e)
    s, p, rx, d, e = _run_i2c_tx(False, True)
    assert s == 1 and p == 1 and rx == [0xA0] and d == 1 and e == 1, (s, p, [hex(x) for x in rx], d, e)
    print("PASS i2c_controller oracle")


if __name__ == "__main__":
    test_uart_rx_oracle()
    test_uart_tx_oracle()
    test_spi_master_oracle()
    test_i2c_oracle()
