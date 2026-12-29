# OmniDrive

Public materials, laboratory notebooks, deployment configurations, and remote control client for **OmniDrive** — a three-wheel omnidirectional mobile robot designed for robotics laboratory classes.

The robot features:
* Three omni-directional wheels with kiwi drive kinematics,
* 2D Hokuyo LiDAR for planar scanning and wall positioning,
* IMU / gyroscope for angular velocity and heading estimation,
* Time-of-Flight (ToF) and ultrasonic distance sensors,
* ESP32 microcontroller handling low-level motor PID and sensor polling,
* Embedded Linux host running hardware proxies and web services, programmed in Python with the [`omni_drive`](https://github.com/omni-drive/omni-drive) SDK.

---

## Quick Start for Students

1. Connect your laptop or tablet to the robot's Wi-Fi network (e.g. `OmniDrive-XXX`).
2. Open your browser:
   * **Web IDE (Notebook):** `http://omnidrive.local/` (or the robot's IP address)
   * **Joystick Remote:** `http://omnidrive.local/joystick/`
3. In the Web IDE, open `notebook.ipynb` and follow the instructions.
4. If you ever need to reset the notebook to a clean initial state, open the terminal in the IDE and run:
   ```bash
   lab-start
   ```
   *(This automatically creates a timestamped backup of your current notebook and restores a fresh template).*

---

## System Architecture

```text
               +-----------------------------------------------------------+
               |                  Client (Laptop / Phone)                  |
               |   [ JupyterLab Web IDE ]   [ Flutter Web Joystick App ]   |
               +-----------------------------------------------------------+
                        | (HTTP & WebSockets)           | (WebSocket /ws)
                        v                               v
       +-------------------------------------------------------------------+
       |                       Nginx Reverse Proxy (Port 80)               |
       |  • /         -> proxy to jupyter-lab:8888                         |
       |  • /joystick -> static files (remote_control/build/web/)          |
       |  • /ws       -> proxy to joystick-server:8765                     |
       +-------------------------------------------------------------------+
                 |                                              |
                 v (:8888)                                      v (:8765)
       +-------------------+                          +--------------------+
       |    jupyter-lab    |                          |  joystick-server   |
       |   (user: guest)   |                          |    (user: omni)    |
       +-------------------+                          +--------------------+
                 | (runs Jupyter kernel)                        |
                 v                                              |
       +-------------------+                                    |
       |  notebook.ipynb   |                                    |
       | (omni_drive SDK)  |                                    |
       +-------------------+                                    |
                 |                                              |
                 +----------------------+-----------------------+
                                        | (omni_drive connects to IPC)
                                        v
     ========================================================================
                      ZeroMQ UNIX Domain Sockets (/tmp/*.ipc)
        • /tmp/esp_commands.ipc (SUB)     • /tmp/esp_telemetry.ipc (PUB)
        • /tmp/lidar_scans.ipc  (PUB)
     ========================================================================
                 ^                                              ^
                 |                                              |
       +-------------------+                          +--------------------+
       |     esp-proxy     |                          |    lidar-proxy     |
       |   (user: omni)    |                          |    (user: omni)    |
       +-------------------+                          +--------------------+
                 | (UART /dev/ttyUSB*)                          | (UART /dev/ttyUSB*)
                 v                                              v
       +-------------------+                          +--------------------+
       |   ESP32 Micro     |                          |   Hokuyo 2D LiDAR  |
       | (Motors & Sensors)|                          |   (Laser Scans)    |
       +-------------------+                          +--------------------+
```

* **Reverse Proxy (Nginx):** Unified entrypoint on port 80:
  * `/` &rarr; Reverse-proxies to `jupyter-lab` (`127.0.0.1:8888`).
  * `/joystick/` &rarr; Serves pre-built static Flutter Web assets directly from `remote_control/build/web/`.
  * `/ws` &rarr; Proxies WebSocket traffic to `joystick-server` (`127.0.0.1:8765`).
* **Decoupled IPC Bus (`/tmp/*.ipc`):**
  * Hardware daemons (`esp-proxy`, `lidar-proxy`) publish telemetry/scans and subscribe to drive commands over ZeroMQ UNIX domain sockets.
  * Generated with `UMask=0000` so that both the developer (`omni`) and student (`guest`) processes can interact with the robot without requiring root or group elevation.
* **Control Sources:**
  * Both student notebooks and the joystick server interact with the robot hardware through the same clean Python `omni_drive` SDK over ZeroMQ IPC.

---

## Deployment & Administration

### Set up a robot

[`omni-image`](imager) prepares an SD card with everything the robot needs. It runs on Linux, macOS and Windows, and needs [uv](https://docs.astral.sh/uv) and [Git](https://git-scm.com):

```bash
uvx --from "git+https://github.com/omni-drive/omni-drive#subdirectory=imager" omni-image
```

1. Set the Wi-Fi name, the passwords and the OmniDrive release in the menu. **Change the default password `omnidrive`**, which is used for both Wi-Fi and SSH.
2. Select **Write the card** and choose the SD card. This erases the whole card.
3. Put the card in the robot's Raspberry Pi 3 or 4 and power it on. It installs Debian, OmniDrive and the matching ESP32 firmware without internet access. This takes up to 15 minutes.

The robot is ready shortly after the green LED starts to blink a heartbeat (two short flashes and a pause). Connect to its Wi-Fi and open `http://omnidrive.local/`, or log in with `ssh omni@omnidrive.local`.

If the installation fails, the Pi writes `omni-install.log` to the card. Turn the Pi off and on to try again.

### Update a robot

Write a new card with the newer release. It replaces everything on the old card, so copy the student notebooks from `/home/guest/lab` first.

To update an installed robot in place, for example during development, copy the changed files to `/home/omni/omni-drive` and run on the robot:

```bash
cd ~/omni-drive/deploy
sudo ./install.sh
```

This needs internet access if the Python dependencies changed. See [deploy/README.md](deploy/README.md) for what the scripts do.

---

## Documentation

Library documentation is published at <https://omni-drive.readthedocs.io/>.

To preview documentation locally:
```bash
cd lab
uv run --group docs mkdocs serve -f ../docs/mkdocs.yml
```
