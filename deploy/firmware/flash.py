from __future__ import annotations

import argparse
import sys
from pathlib import Path

import esptool

from firmware.gpio_reset import EspGpioReset

DEFAULT_PORT = "/dev/ttyAMA0"
BAUD = 921600
FLASH_MODE = "dio"
FLASH_FREQ = "80m"
FLASH_SIZE = "4MB"


def run_esptool(firmware_bin: Path, port: str) -> None:
    """Connects to ESP32 over UART and writes the merged binary at offset 0x0."""
    with esptool.connect_esp(port=port, chip="esp32", before="no-reset") as rom_esp:
        esp = esptool.run_stub(rom_esp)
        if BAUD > esp.ESP_ROM_BAUD:
            esp.change_baud(BAUD)
        esptool.attach_flash(esp)
        esptool.write_flash(
            esp,
            [(0x0, str(firmware_bin))],
            flash_mode=FLASH_MODE,
            flash_freq=FLASH_FREQ,
            flash_size=FLASH_SIZE,
        )
        esptool.reset_chip(esp, "no-reset")


def flash_firmware(firmware_bin: Path, port: str = DEFAULT_PORT) -> int:
    if not firmware_bin.is_file():
        raise FileNotFoundError(f"Firmware binary not found: {firmware_bin}")

    print("=== Flashing OmniDrive ESP32 Firmware ===")
    print(f"  Firmware: {firmware_bin}")
    print(f"  Port:     {port} (baud {BAUD})")

    with EspGpioReset() as gpio:
        gpio.enter_bootloader()
        try:
            run_esptool(firmware_bin, port)
        finally:
            gpio.normal_boot()

    print("=== Firmware flashing completed! ===")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m firmware.flash",
        description="Flash a merged ESP32 firmware .bin onto the OmniDrive robot.",
    )
    parser.add_argument(
        "firmware_bin",
        type=Path,
        help="Path to the merged ESP32 firmware .bin file.",
    )
    parser.add_argument(
        "-p",
        "--port",
        default=DEFAULT_PORT,
        help=f"Serial port (default: {DEFAULT_PORT}).",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return flash_firmware(firmware_bin=args.firmware_bin, port=args.port)
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
