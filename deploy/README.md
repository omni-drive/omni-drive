# OmniDrive Deployment & Services

Backend hardware services, Nginx reverse proxy, and systemd configurations for the OmniDrive robot.

## Services Architecture
* `esp-proxy`: Serial/UART communication with ESP32 microcontroller over ZeroMQ IPC (`/tmp/esp_*.ipc`).
* `lidar-proxy`: Serial driver for Hokuyo LiDAR publishing scans over ZeroMQ IPC (`/tmp/lidar_*.ipc`).
* `joystick-server`: WebSocket server bridging remote control web client with robot control.
* `jupyter-lab`: Browser-accessible JupyterLab notebook server running under the unprivileged `guest` user.
* `admin-panel`: Admin panel for lab instructors (notebooks, student files, updates, sensor readings, logs, Wi-Fi and passwords). Runs as root.
* `nginx`: Reverse proxy serving the Web IDE (`/`), Joystick web app (`/joystick/`), and WebSocket telemetry (`/ws`) on port 80, and the admin panel on port 81 (`/admin` on port 80 redirects there). A separate port keeps scripts in student notebooks away from the panel.

## Provisioning & Deployment

### 1. One-Time System Provisioning (`setup_system.sh`)
Run once when configuring a new robot or OS image:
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

### 2. Service Deployment & Updates (`install.sh`)
Run to deploy or update services whenever repository code changes:
```bash
cd deploy
sudo ./install.sh             # Deploy services + download & flash matching ESP32 firmware
sudo ./install.sh --no-flash  # Deploy services only (skips ESP32 flash)
sudo ./install.sh --from DIR  # Update to the release whose .whl and .bin are in DIR, without internet
```
This script:
* With `--from`: installs the library from DIR, sets its version in `pyproject.toml` and `uv.lock`, and flashes the firmware from DIR. If the library does not work, restores the previous one.
* Synchronizes backend and lab Python dependencies via `uv sync --locked`.
* Unless `--no-flash` is passed: reads the installed `omni-drive` SDK version (requires `>= 0.10.0`), downloads the matching merged ESP32 firmware `.bin` from GitHub Releases into `deploy/firmware/bin/` (if not already cached), and flashes the ESP32 via `python -B -m firmware.flash` (using `esptool` and Raspberry Pi GPIO 23/24 reset).
* Installs three commands for students in `/usr/local/bin`:
  * `lab-start` archives the current files and creates a notebook `lab_<timestamp>.ipynb` from the selected template.
  * `lab-finish` archives the current files and turns the robot off.
  * `lab-archive`, which the other two call, moves the files from `/home/guest/lab` to `/var/lib/omnidrive/archive`. Only root can open the archive. It keeps the last 50 classes (change the number in the admin panel) and skips a class with only an unchanged notebook.
* Allows `guest` to archive files and to turn off or restart the robot with `sudo`, without a password.
* Registers the single `python3` Jupyter kernel pointing to the lab virtual environment.
* Automatically installs and starts systemd units (`esp-proxy`, `lidar-proxy`, `joystick-server`, `jupyter-lab`, `admin-panel`) with `UMask=0000` so ZeroMQ IPC sockets are accessible to `guest`.
* Deploys and reloads the Nginx configuration.
* Displays a live status table of all services and access URLs.

### Admin Panel
Open `http://omnidrive.local/admin` and log in with the SSH password of the robot user. Change it in the panel or with `passwd`.

To update the library and the ESP32 firmware, download the `.whl` and the `.bin` of one release from [GitHub](https://github.com/omni-drive/omni-drive/releases/) and upload both in the panel. It runs `install.sh --from`. A release that needs new Python packages has to be installed with internet access or from a new card.

### 3. Build & Remote Deployment (`send_app.sh`)
Run on your development machine to compile Protobuf, build Flutter Web offline, and sync to the robot:
```bash
./send_app.sh [ROBOT_HOST] [ROBOT_PATH]
# Example: ./send_app.sh omni@omnidrive.local
```
This script:
* Generates Protobuf bindings via `gen_proto.sh`.
* Compiles Flutter Web with `--base-href /joystick/` and `--no-web-resources-cdn`.
* Synchronizes `deploy/services/generated/` and `remote_control/build/web/` to the robot using `rsync` (or `scp` fallback).
