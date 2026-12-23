from __future__ import annotations

from time import sleep
from typing import Self

from gpiozero import DigitalOutputDevice


class EspGpioReset:
    """Controls ESP32 BOOT (GPIO0) and EN pins from Raspberry Pi GPIO."""

    def __init__(self, gpio0_pin: int = 23, en_pin: int = 24) -> None:
        self._gpio0 = DigitalOutputDevice(gpio0_pin, initial_value=True)
        self._en = DigitalOutputDevice(en_pin, initial_value=True)

    def enter_bootloader(self) -> None:
        print(">>> ESP32: entering bootloader")
        self._gpio0.off()
        self._en.off()
        sleep(0.2)

        self._en.on()
        sleep(0.2)

        self._gpio0.on()
        print(">>> ESP32: bootloader ready")

    def normal_boot(self) -> None:
        print(">>> ESP32: restarting ESP32")
        self._en.off()
        sleep(0.2)

        self._en.on()
        sleep(1.0)
        print(">>> ESP32: normal boot")

    def close(self) -> None:
        self._gpio0.close()
        self._en.close()

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()
