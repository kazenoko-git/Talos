"""Generate test model hex and run core RTL verification via iverilog/vvp."""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from software.talos3.compiler import NeuronSpec, Talos3Program, Talos3ReferenceOracle


def build_core_test_program() -> Talos3Program:
    prog = Talos3Program(last_row=63)
    # Cross-bank ring: neuron 0 (Bank0) -> 65 (Bank1) -> 130 (Bank2) -> 195 (Bank3)
    prog.reserve(0, NeuronSpec(threshold=1, bias=0, leak_shift=1, channel=0, input_code=1, input_gain=1))
    prog.reserve(65, NeuronSpec(threshold=1, bias=0, leak_shift=1))
    prog.reserve(130, NeuronSpec(threshold=1, bias=0, leak_shift=1))
    prog.reserve(195, NeuronSpec(threshold=1, bias=0, leak_shift=1))
    prog.connect(0, 65, +1)
    prog.connect(65, 130, +1)
    prog.connect(130, 195, +1)

    # Numerical decay test: mem=-3, leak_shift=1 over 4 steps -> -1 -> 0 -> 0 -> 0
    prog.reserve(10, NeuronSpec(threshold=10, bias=0, leak_shift=1, membrane=-3))
    # Negative saturation test: mem=-32700, bias=-100 -> -32768
    prog.reserve(11, NeuronSpec(threshold=10, bias=-100, leak_shift=0, membrane=-32700))

    # Sanity check oracle matches expectations
    oracle = Talos3ReferenceOracle(prog)
    s1 = oracle.step(0x0001)
    assert s1[0] == 1 and oracle.membranes[10] == -1 and oracle.membranes[11] == -32768
    s2 = oracle.step(0x0000)
    assert s2[65] == 1 and oracle.membranes[10] == 0
    s3 = oracle.step(0x0000)
    assert s3[130] == 1
    s4 = oracle.step(0x0000)
    assert s4[195] == 1
    return prog


def main():
    prog = build_core_test_program()
    img = prog.encode_image()
    hex_path = Path("/tmp/talos3_core_image.hex")
    hex_path.write_text("\n".join(f"{b:02x}" for b in img) + "\n")

    vvp_path = Path("/tmp/talos3_tb_core.vvp")
    sources = [
        ROOT / "src/tt_um_kazenoko_talos3.v",
        ROOT / "src/talos3_core.v",
        ROOT / "src/talos3_loader.v",
        ROOT / "src/talos3_io_engine.v",
        ROOT / "src/talos3_array_core.v",
        ROOT / "src/talos3_bank_lane.v",
        ROOT / "src/talos3_lif_update.v",
        ROOT / "src/talos3_ihp_sram.v",
        ROOT / "src/host_spi.v",
        ROOT / "src/spi_ram.v",
        ROOT / "test/spi_sram_model.v",
        ROOT / "test/talos3/tb_core.v",
    ]
    subprocess.run(
        [
            "iverilog",
            "-g2012",
            "-Wall",
            f'-DIMAGE_HEX="{hex_path}"',
            "-o",
            str(vvp_path),
            *map(str, sources),
        ],
        check=True,
    )
    res = subprocess.run(["vvp", str(vvp_path)], check=True, text=True, capture_output=True)
    print(res.stdout, end="")


if __name__ == "__main__":
    main()
