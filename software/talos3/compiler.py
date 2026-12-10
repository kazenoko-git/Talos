"""Talos 3 neuromorphic compiler, binary image encoder, and bit-exact oracle."""

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

IMAGE_BYTES = 2640
CONFIG_BYTES = 2048
MEMBRANE_BYTES = 512
XBAR_BYTES = 64
IO_CFG_BYTES = 16

# Event bit indices exposed to every neuron channel selector (0..15).
EV_PIN0 = 0
EV_PIN1 = 1
EV_PIN2 = 2
EV_PIN3 = 3
EV_EDGE0 = 4
EV_EDGE1 = 5
EV_EDGE2 = 6
EV_EDGE3 = 7
EV_TIMER0 = 8
EV_TIMER1 = 9
EV_TX_BIT = 10
EV_TX_ACTIVE = 11
EV_PROTO_GO = 12
EV_RX_VALID = 13
EV_UIO6 = 14
EV_UIO7 = 15

# Fixed Bank-3 action neuron indices (rows 0..15 -> global neurons 192..207).
ACT_SLOT0_CLR = 192
ACT_SLOT0_SET = 193
ACT_SLOT1_CLR = 194
ACT_SLOT1_SET = 195
ACT_SLOT2_CLR = 196
ACT_SLOT2_SET = 197
ACT_SLOT3_CLR = 198
ACT_SLOT3_SET = 199
ACT_T0_ARM = 200
ACT_T0_STOP = 201
ACT_TX_SHIFT = 202
ACT_RX_SHIFT = 203
ACT_RX_COMMIT = 204
ACT_PROTO_DONE = 205
ACT_PROTO_ERR = 206
ACT_T1_ARM = 207


def ceil_mag_decay(membrane: int, leak_shift: int) -> int:
    if leak_shift == 0:
        return 0
    if membrane >= 0:
        return (membrane + (1 << leak_shift) - 1) >> leak_shift
    return -((abs(membrane) + (1 << leak_shift) - 1) >> leak_shift)


def _s16(val: int) -> int:
    val &= 0xFFFF
    return val - 0x10000 if val >= 0x8000 else val


@dataclass
class NeuronSpec:
    threshold: int = 1
    bias: int = 0
    gain: int = 1
    leak_shift: int = 1
    channel: int = 0
    input_code: int = 0
    input_gain: int = 0
    membrane: int = 0
    edges: List[Tuple[int, int]] = field(default_factory=list)  # (slot_0..63, sign +1/-1)


@dataclass
class IoConfig:
    io_enable: bool = False
    step_on_t0: bool = False
    step_on_t1: bool = False
    step_on_edge: bool = False
    msb_first: bool = False
    rx_sample_idx: int = 0
    host_ev_override: bool = False
    t0_period: int = 0
    t0_phase: int = 0
    t1_period: int = 0
    slots: List[Tuple[int, bool]] = field(default_factory=lambda: [(7, False)] * 4)
    pin_init: int = 0
    od_mask: int = 0
    samples: List[Tuple[int, bool]] = field(default_factory=lambda: [(0, False)] * 4)
    edges: List[Tuple[int, int]] = field(default_factory=lambda: [(0, 0)] * 4)
    arm_t0_on_edge: int = 0

    def to_bytes(self) -> bytes:
        out = bytearray(16)
        out[0] = (
            (1 if self.io_enable else 0)
            | ((1 if self.step_on_t0 else 0) << 1)
            | ((1 if self.step_on_t1 else 0) << 2)
            | ((1 if self.step_on_edge else 0) << 3)
            | ((1 if self.msb_first else 0) << 4)
            | ((self.rx_sample_idx & 0x3) << 5)
            | ((1 if self.host_ev_override else 0) << 7)
        )
        out[1] = self.t0_period & 0xFF
        out[2] = (self.t0_period >> 8) & 0xFF
        out[3] = self.t0_phase & 0xFF
        out[4] = (self.t0_phase >> 8) & 0xFF
        out[5] = self.t1_period & 0xFF
        out[6] = (self.t1_period >> 8) & 0xFF

        s = [((pin & 0x7) | ((1 if align else 0) << 3)) for pin, align in self.slots]
        out[7] = s[0] | (s[1] << 4)
        out[8] = s[2] | (s[3] << 4)
        out[9] = self.pin_init & 0x7F
        out[10] = self.od_mask & 0x3

        sm = [((pin & 0x7) | ((1 if inv else 0) << 3)) for pin, inv in self.samples]
        out[11] = sm[0] | (sm[1] << 4)
        out[12] = sm[2] | (sm[3] << 4)

        ep = [pin & 0x7 for pin, _ in self.edges]
        em = [mode & 0x3 for _, mode in self.edges]
        out[13] = ep[0] | (ep[1] << 3) | (em[0] << 6)
        out[14] = ep[2] | (ep[3] << 3) | (em[1] << 6)
        out[15] = em[2] | (em[3] << 2) | ((self.arm_t0_on_edge & 0xF) << 4)
        return bytes(out)


def pack_neuron(spec: NeuronSpec) -> int:
    if not (1 <= spec.threshold <= 255):
        raise ValueError(f"threshold {spec.threshold} out of [1, 255]")
    if not (-128 <= spec.bias <= 127):
        raise ValueError(f"bias {spec.bias} out of [-128, 127]")
    if not (0 <= spec.gain <= 15):
        raise ValueError(f"gain {spec.gain} out of [0, 15]")
    if not (0 <= spec.leak_shift <= 7):
        raise ValueError(f"leak_shift {spec.leak_shift} out of [0, 7]")
    if not (0 <= spec.channel <= 15):
        raise ValueError(f"channel {spec.channel} out of [0, 15]")
    if spec.input_code not in (0, 1, 2):
        raise ValueError(f"input_code {spec.input_code} must be 0, 1, or 2")
    if not (0 <= spec.input_gain <= 7):
        raise ValueError(f"input_gain {spec.input_gain} out of [0, 7]")
    if len(spec.edges) > 4:
        raise ValueError(f"at most 4 edges per neuron, got {len(spec.edges)}")

    word = (
        (spec.threshold & 0xFF)
        | ((spec.bias & 0xFF) << 8)
        | ((spec.gain & 0xF) << 16)
        | ((spec.leak_shift & 0x7) << 20)
        | ((spec.channel & 0xF) << 23)
        | ((spec.input_code & 0x3) << 27)
        | ((spec.input_gain & 0x7) << 29)
    )
    for idx, (slot, sign) in enumerate(spec.edges):
        if not (0 <= slot <= 63):
            raise ValueError(f"edge slot {slot} out of [0, 63]")
        if sign == 1:
            code = 1
        elif sign == -1:
            code = 2
        elif sign == 0:
            code = 0
        else:
            raise ValueError(f"invalid ternary sign {sign}")
        word |= ((slot & 0x3F) | (code << 6)) << (32 + 8 * idx)
    return word


class Talos3Program:
    """Builds a 256-neuron cross-bank graph, crossbar tap table, and I/O setup."""

    def __init__(self, last_row: int = 31) -> None:
        if not (0 <= last_row <= 63):
            raise ValueError("last_row must be in [0, 63]")
        self.last_row = last_row
        self.neurons: Dict[int, NeuronSpec] = {}
        self.names: Dict[str, int] = {}
        self.io = IoConfig()
        # Default identity for slots 48..63 of each bank.
        self.xbar: List[int] = [48 + (idx % 16) for idx in range(64)]
        self._tap_used: Dict[Tuple[int, int], List[int]] = {
            (dst, src): [] for dst in range(4) for src in range(4)
        }
        self._next_row = [0, 0, 0, 16]  # Bank 3 rows 0..15 are action drivers.

    def reserve(self, neuron_id: int, spec: Optional[NeuronSpec] = None, name: Optional[str] = None) -> int:
        if not (0 <= neuron_id <= 255):
            raise ValueError(f"neuron_id {neuron_id} out of range")
        row = neuron_id % 64
        if row > self.last_row:
            raise ValueError(f"neuron {neuron_id} (row {row}) exceeds last_row={self.last_row}")
        if neuron_id not in self.neurons:
            self.neurons[neuron_id] = spec if spec is not None else NeuronSpec()
        elif spec is not None:
            self.neurons[neuron_id] = spec
        if name:
            self.names[name] = neuron_id
        return neuron_id

    def alloc(self, bank: int, spec: NeuronSpec, name: Optional[str] = None) -> int:
        if not (0 <= bank <= 3):
            raise ValueError("bank must be in [0, 3]")
        while self._next_row[bank] <= self.last_row:
            row = self._next_row[bank]
            self._next_row[bank] += 1
            nid = 64 * bank + row
            if nid not in self.neurons:
                return self.reserve(nid, spec, name=name)
        raise ValueError(f"no free neurons in bank {bank} up to last_row={self.last_row}")

    def neuron(self, name: str) -> int:
        return self.names[name]

    def _resolve_slot(self, dst_bank: int, src_neuron: int) -> int:
        src_bank, src_row = src_neuron // 64, src_neuron % 64
        if src_bank == dst_bank and src_row < 48:
            return src_row
        taps = self._tap_used[(dst_bank, src_bank)]
        if src_row in taps:
            k = taps.index(src_row)
        else:
            if len(taps) >= 4:
                raise ValueError(
                    f"cross-bank tap limit exceeded: bank {src_bank} -> bank {dst_bank} already uses {taps}"
                )
            k = len(taps)
            taps.append(src_row)
            self.xbar[16 * dst_bank + 4 * src_bank + k] = src_row
        return 48 + 4 * src_bank + k

    def connect(self, src_neuron: int, dst_neuron: int, sign: int = 1) -> None:
        if src_neuron not in self.neurons:
            self.reserve(src_neuron)
        if dst_neuron not in self.neurons:
            self.reserve(dst_neuron)
        dst_bank = dst_neuron // 64
        slot = self._resolve_slot(dst_bank, src_neuron)
        dst = self.neurons[dst_neuron]
        if len(dst.edges) >= 4:
            raise ValueError(f"neuron {dst_neuron} already has 4 edges")
        dst.edges.append((slot, sign))

    def config_word(self, neuron_id: int) -> int:
        if neuron_id in self.neurons:
            return pack_neuron(self.neurons[neuron_id])
        return pack_neuron(NeuronSpec(threshold=1, bias=0, leak_shift=1))

    def encode_image(self) -> bytes:
        buf = bytearray(IMAGE_BYTES)
        for nid in range(256):
            cfg = self.config_word(nid)
            mem = _s16(self.neurons[nid].membrane) & 0xFFFF if nid in self.neurons else 0
            buf[8 * nid : 8 * nid + 8] = cfg.to_bytes(8, "little")
            buf[CONFIG_BYTES + 2 * nid : CONFIG_BYTES + 2 * nid + 2] = mem.to_bytes(2, "little")
        for idx, val in enumerate(self.xbar):
            buf[CONFIG_BYTES + MEMBRANE_BYTES + idx] = val & 0x3F
        buf[CONFIG_BYTES + MEMBRANE_BYTES + XBAR_BYTES :] = self.io.to_bytes()
        return bytes(buf)

    def active_neurons(self) -> List[int]:
        return sorted(self.neurons.keys())


class Talos3ReferenceOracle:
    """Cycle-by-cycle numerical reference model of talos3_array_core."""

    def __init__(self, program: Optional[Talos3Program] = None) -> None:
        self.configs: List[int] = [pack_neuron(NeuronSpec())] * 256
        self.membranes: List[int] = [0] * 256
        self.xbar: List[int] = [48 + (idx % 16) for idx in range(64)]
        self.spikes: List[int] = [0] * 256
        self.last_row: int = 63
        if program is not None:
            self.load_program(program)

    def load_program(self, program: Talos3Program) -> None:
        self.last_row = program.last_row
        self.xbar = list(program.xbar)
        self.spikes = [0] * 256
        for nid in range(256):
            self.configs[nid] = program.config_word(nid)
            self.membranes[nid] = _s16(program.neurons[nid].membrane) if nid in program.neurons else 0

    def step(self, events: int) -> List[int]:
        next_spikes = [0] * 256
        for b in range(4):
            xbar_view = []
            for t in range(4):
                for k in range(4):
                    sel = self.xbar[16 * b + 4 * t + k]
                    xbar_view.append(self.spikes[64 * t + sel])
            spike_view = self.spikes[64 * b : 64 * b + 48] + xbar_view

            for row in range(self.last_row + 1):
                nid = 64 * b + row
                w = self.configs[nid]
                threshold = w & 0xFF
                bias_u8 = (w >> 8) & 0xFF
                bias = bias_u8 - 256 if bias_u8 >= 128 else bias_u8
                gain = (w >> 16) & 0xF
                leak_shift = (w >> 20) & 0x7
                channel = (w >> 23) & 0xF
                input_code = (w >> 27) & 0x3
                input_gain = (w >> 29) & 0x7

                edge_sum = 0
                for slot in range(4):
                    sd = (w >> (32 + 8 * slot)) & 0xFF
                    src_idx = sd & 0x3F
                    sign_code = (sd >> 6) & 0x3
                    if spike_view[src_idx]:
                        if sign_code == 1:
                            edge_sum += 1
                        elif sign_code == 2:
                            edge_sum -= 1

                ev_bit = (events >> channel) & 1
                drive = 0
                if ev_bit:
                    if input_code == 1:
                        drive = input_gain
                    elif input_code == 2:
                        drive = -input_gain

                v = self.membranes[nid]
                total = v - ceil_mag_decay(v, leak_shift) + edge_sum * gain + bias + drive
                if total >= threshold:
                    next_spikes[nid] = 1
                    self.membranes[nid] = 0
                else:
                    next_spikes[nid] = 0
                    self.membranes[nid] = max(-32768, min(32767, total))
        self.spikes = next_spikes
        return list(self.spikes)
