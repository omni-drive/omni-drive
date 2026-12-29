# OmniDrive Deployment & Services

Backend hardware services, Nginx reverse proxy, and systemd configurations for the OmniDrive robot.

## Services Architecture
* `esp-proxy`: Serial/UART communication with ESP32 microcontroller over ZeroMQ IPC (`/tmp/esp_*.ipc`).
* `lidar-proxy`: Serial driver for Hokuyo LiDAR publishing scans over ZeroMQ IPC (`/tmp/lidar_*.ipc`).
* `joystick-server`: WebSocket server bridging remote control web client with robot control.
* `jupyter-lab`: Browser-accessible JupyterLab notebook server running under the unprivileged `guest` user.
* `nginx`: Reverse proxy serving the Web IDE (`/`), Joystick web app (`/joystick/`), and WebSocket telemetry (`/ws`).

## Provisioning & Deployment

### 1. One-Time System Provisioning (`setup_system.sh`)
[`omni-image`](../imager) runs this script when it installs a robot. Run it by hand only on a system that was not installed from an `omni-image` card:
```bash
cd deploy
sudo ./setup_system.sh
```
This script:
* Installs required OS packages (`nginx`, `curl`).
* Installs `uv` package manager system-wide (`/usr/local/bin`) if not already present.
* Creates the unprivileged student account (`guest`) with no sudo privileges.
* Adds the developer user to the `dialout` group for serial port access.
* Sets permissions on `/home/<user>` to read-only for students (`r-x`).
* Prepares the unprivileged student workspace directory `/home/guest/lab`.
* Installs the global `lab-start` system command in `/usr/local/bin` to allow students to initialize a new timestamped notebook (`lab_<timestamp>.ipynb`) from the master template.
* Installs the global `lab-finish` system command in `/usr/local/bin` allowing students to safely power off the robot without entering sudo passwords.

### 2. Service Deployment & Updates (`install.sh`)
Run to deploy or update services whenever repository code changes:
```bash
cd deploy
sudo ./install.sh
```
This script:
* Synchronizes backend and lab Python dependencies via `uv sync`.
* Registers the single `python3` Jupyter kernel pointing to the lab virtual environment.
* Automatically installs and starts systemd units (`esp-proxy`, `lidar-proxy`, `joystick-server`, `jupyter-lab`) with `UMask=0000` so ZeroMQ IPC sockets are accessible to `guest`.
* Deploys and reloads the Nginx configuration.
* Displays a live status table of all services and access URLs.
