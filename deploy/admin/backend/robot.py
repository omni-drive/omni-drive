import asyncio
import contextlib
import logging
import shutil
import time
from pathlib import Path

import psutil
import zmq
import zmq.asyncio
from omni_drive.generated import robot_pb2
from omni_drive.transport.ipc import IPC

from admin.backend.notebooks import stop_editor
from admin.backend.status import temperature
from admin.backend.system import STATE, Problem, run

logger = logging.getLogger("RobotAdmin")


def subscribe(address: str) -> zmq.asyncio.Socket:
    subscriber = zmq.asyncio.Context.instance().socket(zmq.SUB)
    subscriber.setsockopt(zmq.SUBSCRIBE, b"")
    subscriber.setsockopt(zmq.CONFLATE, 1)
    subscriber.connect(address)
    return subscriber


class Robot:
    def __init__(self) -> None:
        self.latest: robot_pb2.TelemetryResponse | None = None
        self.received = self.scanned = float("-inf")

    async def listen(self) -> None:
        messages = subscribe(IPC.ESP_TELEMETRY)
        while True:
            raw = await messages.recv()
            try:
                self.latest = robot_pb2.TelemetryResponse.FromString(raw)
                self.received = time.monotonic()
            except Exception:
                logger.warning("Garbled telemetry message")

    async def listen_lidar(self) -> None:
        scans = subscribe(IPC.LIDAR_SCANS)
        while True:
            await scans.recv()
            self.scanned = time.monotonic()

    def telemetry(self) -> robot_pb2.TelemetryResponse | None:
        return self.latest if time.monotonic() - self.received < 2 else None

    def lidar(self) -> str:
        if time.monotonic() - self.scanned < 2:
            return "scanning"
        plugged = any(Path("/dev").glob("ttyACM*"))
        return "connected, not scanning" if plugged else "not connected"

    def state(self) -> dict[str, str]:
        telemetry, heat, disk = self.telemetry(), temperature(), shutil.disk_usage(STATE)
        ram, minutes = psutil.virtual_memory(), int(time.monotonic() // 60)
        voltage = telemetry and f"{telemetry.diagnostics.power.voltage:.1f} V"
        return {
            "Battery": voltage or "no reading",
            "ESP32": "connected" if telemetry else "not connected",
            "LiDAR": self.lidar(),
            "Raspberry Pi": f"{heat:.0f} °C" if heat else "no reading",
            "Processor": f"{psutil.cpu_percent():.0f}%",
            "RAM": f"{(ram.total - ram.available) / 1e9:.1f} / {ram.total / 1e9:.0f} GB",
            "Memory card": f"{disk.used / 1e9:.1f} / {disk.total / 1e9:.0f} GB",
            "Running for": f"{minutes // 60} h {minutes % 60} min",
        }

    async def stop(self) -> None:
        await asyncio.to_thread(stop_editor)
        try:
            await asyncio.to_thread(run, "systemctl", "restart", "jupyter-lab", "joystick-server")
        finally:
            await self.stop_wheels()
        if not self.telemetry():
            raise Problem(
                "Student programs stopped, but the ESP32 does not answer."
                " If the wheels are turning, use the power switch."
            )

    async def stop_wheels(self) -> None:
        command = robot_pb2.VelocityCommand()
        command.raw_speeds.SetInParent()
        with zmq.asyncio.Context.instance().socket(zmq.PUSH) as commands:
            commands.setsockopt(zmq.LINGER, 0)
            commands.setsockopt(zmq.SNDHWM, 1)
            commands.connect(IPC.ESP_COMMANDS)
            for _ in range(10):
                with contextlib.suppress(zmq.Again):
                    await commands.send(command.SerializeToString(), flags=zmq.NOBLOCK)
                await asyncio.sleep(0.05)


robot = Robot()
