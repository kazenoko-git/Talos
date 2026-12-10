"""Compile and run continuous post-fab reprogrammability proof across UART, SPI, and I2C."""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from software.talos3.demos import (
    build_i2c_controller_demo,
    build_spi_master_demo,
    build_uart_rx_demo,
    build_uart_tx_demo,
)


def write_hex(prog, path: Path) -> None:
    img = prog.encode_image()
    path.write_text("\n".join(f"{b:02x}" for b in img) + "\n")


def main():
    uart_rx_hex = Path("/tmp/talos3_uart_rx.hex")
    uart_tx_hex = Path("/tmp/talos3_uart_tx.hex")
    spi_hex = Path("/tmp/talos3_spi.hex")
    i2c_hex = Path("/tmp/talos3_i2c.hex")

    write_hex(build_uart_rx_demo(bit_cycles=100), uart_rx_hex)
    write_hex(build_uart_tx_demo(bit_cycles=100), uart_tx_hex)
    write_hex(build_spi_master_demo(half_period=60), spi_hex)
    write_hex(build_i2c_controller_demo(half_period=60), i2c_hex)

    vvp_path = Path("/tmp/talos3_tb_protocols.vvp")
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
        ROOT / "test/talos3/tb_protocols.v",
    ]
    subprocess.run(
        [
            "iverilog",
            "-g2012",
            "-Wall",
            f'-DUART_RX_HEX="{uart_rx_hex}"',
            f'-DUART_TX_HEX="{uart_tx_hex}"',
            f'-DSPI_HEX="{spi_hex}"',
            f'-DI2C_HEX="{i2c_hex}"',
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
