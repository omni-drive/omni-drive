#!/usr/bin/env bash

set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
DEPLOY_DIR="$SCRIPT_DIR"
VENV_DIR="$DEPLOY_DIR/.venv"
PYTHON_BIN="$VENV_DIR/bin/python"
LAB_DIR="$PROJECT_ROOT/lab"
LAB_PYTHON="$LAB_DIR/.venv/bin/python"
ROBOT_USER="${SUDO_USER:-$USER}"

# Ensure local and system bin are in PATH for uv
export PATH="/usr/local/bin:$HOME/.local/bin:/home/${ROBOT_USER}/.local/bin:$PATH"

SERVICES=(
  esp-proxy.service
  lidar-proxy.service
  joystick-server.service
  jupyter-lab.service
  admin-panel.service
)

FLASH_ESP=true
FLASH_FAILED=false
MIN_FIRMWARE_VERSION="0.10.0"
RELEASES="https://github.com/omni-drive/omni-drive/releases/download"
RELEASE_DIR=""

usage() {
  cat <<EOF
Usage: sudo ./install.sh [OPTIONS]

Options:
  --from DIR   Update to the release whose .whl and .bin are in DIR, without internet
  --no-flash   Skip downloading and flashing ESP32 firmware
  -h, --help   Show this help message
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --from)
      RELEASE_DIR="${2:?--from needs a folder}"
      shift 2
      ;;
    --no-flash)
      FLASH_ESP=false
      shift
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      echo "Error: Unknown option: $1" >&2
      usage >&2
      exit 1
      ;;
  esac
done

echo "=== OmniDrive Robot Installation ==="

# Check root/sudo
if [ "${EUID:-$(id -u)}" -ne 0 ]; then
  echo "Error: This script must be run with sudo: sudo ./install.sh"
  exit 1
fi

# ==========================================
# 1. Environment check and synchronization
# ==========================================
if ! command -v uv >/dev/null 2>&1; then
  echo "Error: 'uv' package manager is not installed."
  echo "Please run 'sudo ./setup_system.sh' first."
  exit 1
fi

python_home() {
  dirname "$(dirname "$(readlink -m "$1")")"
}
for folder in "$PROJECT_ROOT" "$(python_home "$PYTHON_BIN")" "$(python_home "$LAB_PYTHON")"; do
  [ ! -d "$folder" ] || find "$folder" \( -name __pycache__ -perm -o+w \
    -o -path '*/__pycache__/*' -user guest \) -prune -exec rm -rf {} +
done

as_robot_user() {
  sudo -u "$ROBOT_USER" env PATH="$PATH" "$@"
}

sync_packages() {
  local command=(as_robot_user uv sync --locked --compile-bytecode --directory "$1")
  "${command[@]}" --offline 2>/dev/null || "${command[@]}"
}

use_library() {
  local url hash project
  url="$RELEASES/v$VERSION/$(basename "$LIBRARY")"
  hash="$(sha256sum "$LIBRARY" | cut -d' ' -f1)"
  for project in "$DEPLOY_DIR" "$LAB_DIR"; do
    as_robot_user uv pip install -q --no-cache --no-index --reinstall-package omni-drive \
      --python "$project/.venv" "$LIBRARY" || return 1
    echo "{\"url\": \"$url\", \"archive_info\": {}}" |
      as_robot_user tee "$project"/.venv/lib/python*/site-packages/omni_drive-*.dist-info/direct_url.json >/dev/null || return 1
    as_robot_user sed -i "s#$RELEASES/v[^/]*/omni_drive-[^\"]*#$url#
      s#\(/omni_drive-[^\"]*\", hash = \"sha256:\)[0-9a-f]*#\1$hash#
      /^name = \"omni-drive\"\$/{n;s/.*/version = \"$VERSION\"/}" "$project/pyproject.toml" "$project/uv.lock" || return 1
  done
  (cd "$DEPLOY_DIR" && as_robot_user "$PYTHON_BIN" -B -c \
    "import services.esp_proxy, services.lidar_proxy, services.joystick_server, admin.main") &&
    as_robot_user "$LAB_PYTHON" -B -c "import omni_drive"
}

if [ -n "$RELEASE_DIR" ]; then
  LIBRARY="$(find "$RELEASE_DIR" -maxdepth 1 -name 'omni_drive-*.whl')"
  VERSION="$(basename "$LIBRARY" | cut -d- -f2)"
  FIRMWARE="$RELEASE_DIR/omni-drive-firmware-v$VERSION.bin"
  if [ ! -f "$LIBRARY" ] || [ ! -f "$FIRMWARE" ]; then
    echo "Error: $RELEASE_DIR must have the .whl and the .bin of one release." >&2
    exit 1
  fi

  echo "Installing library $VERSION..."
  BACKUP="$(mktemp -d)"
  trap 'rm -rf "$BACKUP"' EXIT
  for project in deploy lab; do
    (cd "$PROJECT_ROOT/$project" && chown -R "$ROBOT_USER:$ROBOT_USER" .venv/lib/python*/site-packages/omni_drive{,-*.dist-info} &&
      tar -cf "$BACKUP/$project.tar" pyproject.toml uv.lock .venv/lib/python*/site-packages/omni_drive{,-*.dist-info})
  done
  if ! use_library; then
    for project in deploy lab; do
      (cd "$PROJECT_ROOT/$project" && rm -rf .venv/lib/python*/site-packages/omni_drive{,-*.dist-info} && tar -xpf "$BACKUP/$project.tar")
    done
    echo "Error: this library does not work on this robot, the previous one was restored." >&2
    exit 1
  fi
  install -D -o "$ROBOT_USER" -g "$ROBOT_USER" -m 644 "$FIRMWARE" "$DEPLOY_DIR/firmware/bin/$(basename "$FIRMWARE")"
  sync
fi

echo "Synchronizing backend dependencies with 'uv sync --locked'..."
sync_packages "$DEPLOY_DIR"

if [ ! -f "$PYTHON_BIN" ]; then
  echo "Error: Python executable not found at $PYTHON_BIN."
  exit 1
fi

echo "Synchronizing lab dependencies with 'uv sync --locked'..."
sync_packages "$LAB_DIR"
if [ ! -f "$LAB_PYTHON" ]; then
  echo "Error: Lab Python executable not found at $LAB_PYTHON."
  exit 1
fi

# Link lab directory to virtualenv sys.path so files living next to .venv (e.g. recorders.py) are directly importable
echo "Configuring lab directory in virtualenv sys.path..."
"$LAB_PYTHON" -B -c "
import sysconfig, pathlib
sp = pathlib.Path(sysconfig.get_path('purelib'))
(sp / 'lab.pth').write_text('$LAB_DIR\n')
" 2>/dev/null || true

chmod -R go=rX "$LAB_DIR/.venv" 2>/dev/null || true

# Register single 'python3' kernel pointing to lab virtualenv
echo "Registering 'python3' Jupyter kernel..."
"$LAB_PYTHON" -B -m ipykernel install \
  --prefix "$LAB_DIR/.venv" \
  --name python3 \
  --display-name "Python 3 (OmniDrive)" \
  --env BOKEH_RESOURCES inline >/dev/null 2>&1 || true

if [ ! -f "$PROJECT_ROOT/remote_control/build/web/index.html" ]; then
  echo "Warning: Built web client not found at $PROJECT_ROOT/remote_control/build/web/index.html"
  echo "Route /joystick/ will not be available until remote_control is built."
fi

# ==========================================
# 2. Download and flash ESP32 firmware (skip with --no-flash)
# ==========================================
if [ "$FLASH_ESP" = "true" ]; then
  SDK_VERSION="$("$PYTHON_BIN" -B -c 'import importlib.metadata; print(importlib.metadata.version("omni-drive"))' 2>/dev/null || true)"

  if [ -n "$SDK_VERSION" ]; then
    if "$PYTHON_BIN" -B -c '
import sys
from packaging.version import Version
sys.exit(0 if Version(sys.argv[1]) >= Version(sys.argv[2]) else 1)
' "$SDK_VERSION" "$MIN_FIRMWARE_VERSION" 2>/dev/null; then
      FIRMWARE_TAG="v${SDK_VERSION}"
      FIRMWARE_DIR="$DEPLOY_DIR/firmware/bin"
      FIRMWARE_BIN="$FIRMWARE_DIR/omni-drive-firmware-${FIRMWARE_TAG}.bin"
      FIRMWARE_URL="https://github.com/omni-drive/omni-drive/releases/download/${FIRMWARE_TAG}/omni-drive-firmware-${FIRMWARE_TAG}.bin"

      mkdir -p "$FIRMWARE_DIR"
      if [ -n "${SUDO_USER:-}" ]; then
        chown "$SUDO_USER:$SUDO_USER" "$FIRMWARE_DIR"
      fi

      if [ ! -f "$FIRMWARE_BIN" ]; then
        echo "Downloading ESP32 firmware ${FIRMWARE_TAG} from ${FIRMWARE_URL}..."
        TMP_FIRMWARE="${FIRMWARE_BIN}.tmp"
        if curl -fL --progress-bar "$FIRMWARE_URL" -o "$TMP_FIRMWARE"; then
          mv "$TMP_FIRMWARE" "$FIRMWARE_BIN"
          if [ -n "${SUDO_USER:-}" ]; then
            chown "$SUDO_USER:$SUDO_USER" "$FIRMWARE_BIN"
          fi
        else
          rm -f "$TMP_FIRMWARE"
          echo "Warning: Could not download ESP32 firmware ${FIRMWARE_TAG} (offline or release has no firmware asset). Skipping flash."
        fi
      else
        echo "Using cached ESP32 firmware: $FIRMWARE_BIN"
      fi

      if [ -f "$FIRMWARE_BIN" ]; then
        if systemctl is-active --quiet esp-proxy.service 2>/dev/null; then
          echo "Stopping esp-proxy.service before flashing ESP32..."
          systemctl stop esp-proxy.service
          sleep 0.5
        fi
        if ! PYTHONPATH="$DEPLOY_DIR" "$PYTHON_BIN" -B -m firmware.flash "$FIRMWARE_BIN"; then
          echo "Warning: ESP32 firmware flash failed! Continuing with service deployment..." >&2
          FLASH_FAILED=true
        else
          rm -f /var/lib/omni-image/flash-esp32
        fi
      fi
    else
      echo "Warning: Refusing to flash ESP32 firmware v${SDK_VERSION} (minimum supported version is v${MIN_FIRMWARE_VERSION}). Skipping flash." >&2
    fi
  else
    echo "Warning: Could not read installed omni-drive version. Skipping ESP32 flash."
  fi
else
  echo "Skipping ESP32 firmware flash (--no-flash)."
fi

echo "Installing lab-start, lab-archive and lab-finish to /usr/local/bin..."
for command in lab-start lab-archive lab-finish; do
  sed "s|{{PROJECT_ROOT}}|${PROJECT_ROOT}|g" "$SCRIPT_DIR/$command" > "/usr/local/bin/$command"
done
chmod 755 /usr/local/bin/lab-{start,archive,finish}

echo "Allowing 'guest' user to archive the lab files and power off..."
cat << 'EOF' > /etc/sudoers.d/020-guest-poweroff
guest ALL=(root) NOPASSWD: /usr/local/bin/lab-archive "", /usr/local/bin/lab-finish "", /sbin/poweroff, /usr/sbin/poweroff, /sbin/reboot, /usr/sbin/reboot, /sbin/shutdown, /usr/sbin/shutdown, /bin/systemctl poweroff, /usr/bin/systemctl poweroff
EOF
chmod 0440 /etc/sudoers.d/020-guest-poweroff

# ==========================================
# 3. Generate and install systemd services
# ==========================================
create_service() {
  local service_name="$1"
  local description="$2"
  local exec_start="$3"
  local user="${4:-$ROBOT_USER}"
  local work_dir="${5:-$DEPLOY_DIR}"
  local options="${6:-}"

  tee "/etc/systemd/system/${service_name}.service" > /dev/null <<EOF
[Unit]
Description=${description}
After=network.target
StartLimitIntervalSec=0

[Service]
Type=simple
User=${user}
${options}
WorkingDirectory=${work_dir}
Environment="PYTHONUNBUFFERED=1"
Environment="PYTHONDONTWRITEBYTECODE=1"
Environment="BOKEH_RESOURCES=inline"
UMask=0000
ExecStart=${exec_start}
Restart=always
RestartSec=2
StandardOutput=journal
StandardError=journal
SyslogIdentifier=omni-${service_name}

[Install]
WantedBy=multi-user.target
EOF
}

echo "Generating and installing systemd services..."
create_service "esp-proxy" "OmniDrive ESP32 Proxy" "${PYTHON_BIN} -m services.esp_proxy"
create_service "lidar-proxy" "OmniDrive LiDAR Proxy" "${PYTHON_BIN} -m services.lidar_proxy"
create_service "joystick-server" "OmniDrive Joystick WebSocket Server" "${PYTHON_BIN} -m services.joystick_server"
create_service "jupyter-lab" "OmniDrive JupyterLab Server for Students" \
  "${LAB_PYTHON} -m jupyterlab --ip=127.0.0.1 --port=8888 --no-browser --ServerApp.token='' --ServerApp.password='' --ServerApp.allow_remote_access=True --ServerApp.root_dir=/home/guest/lab" \
  "guest" \
  "/home/guest/lab"
create_service "admin-panel" "OmniDrive Admin Panel" "${PYTHON_BIN} -m admin.main" "root" "$DEPLOY_DIR" \
  $'Group=www-data\nRuntimeDirectory=omnidrive-admin\nRuntimeDirectoryMode=0750'

systemctl daemon-reload
systemctl enable "${SERVICES[@]}"
systemctl restart "${SERVICES[@]}"

# ==========================================
# 4. Configure Nginx reverse proxy
# ==========================================
NGINX_TEMPLATE="$SCRIPT_DIR/nginx/omnidrive"
NGINX_TARGET="/etc/nginx/sites-available/omnidrive"

if command -v nginx >/dev/null 2>&1; then
  echo "Configuring Nginx reverse proxy..."
  sed "s|{{PROJECT_ROOT}}|${PROJECT_ROOT}|g" "$NGINX_TEMPLATE" | tee "$NGINX_TARGET" > /dev/null
  ln -sf "$NGINX_TARGET" /etc/nginx/sites-enabled/omnidrive
  rm -f /etc/nginx/sites-enabled/default

  if nginx -t >/dev/null 2>&1; then
    systemctl reload nginx || systemctl restart nginx
    echo "Nginx configured and reloaded successfully."
  else
    echo "Warning: Nginx configuration test failed."
  fi
else
  echo "Warning: Nginx is not installed. Please run 'sudo ./setup_system.sh' first."
fi

sync

# ==========================================
# 5. Display service status summary
# ==========================================
CHECK_SERVICES=(
  esp-proxy.service
  lidar-proxy.service
  joystick-server.service
  jupyter-lab.service
  admin-panel.service
  nginx.service
)

# ANSI colors
GREEN="\e[32m"
YELLOW="\e[33m"
RED="\e[31m"
BOLD="\e[1m"
RESET="\e[0m"

printf "\n${BOLD}%-32s %-14s %s${RESET}\n" "SERVICE" "STATUS" "SUBSTATE"
printf "%-32s %-14s %s\n" "--------------------------------" "--------------" "--------"

for service in "${CHECK_SERVICES[@]}"; do
  status="$(systemctl is-active "$service" 2>/dev/null || echo "unknown")"
  substate="$(systemctl show -p SubState --value "$service" 2>/dev/null || echo "unknown")"

  if [[ "$status" == "active" ]]; then
    printf "%-32s ${GREEN}%-14s${RESET} (%s)\n" "$service" "● active" "$substate"
  elif [[ "$status" == "activating" ]]; then
    printf "%-32s ${YELLOW}%-14s${RESET} (%s)\n" "$service" "▲ activating" "$substate"
  else
    printf "%-32s ${RED}%-14s${RESET} (%s)\n" "$service" "○ $status" "$substate"
  fi
done

echo ""
echo "=================================================="
echo -e "${BOLD}OmniDrive robot installation completed!${RESET}"
echo ""
echo "Access URLs:"
echo "  • Web IDE (JupyterLab):   http://omnidrive.local/"
echo "  • Admin Panel:           http://omnidrive.local/admin"
echo "  • Remote Control:        http://omnidrive.local/joystick/"
echo "  • WebSocket Telemetry:   ws://omnidrive.local/ws"
echo "=================================================="
echo ""

if [ "$FLASH_FAILED" = "true" ]; then
  echo -e "${RED}${BOLD}WARNING: ESP32 firmware flashing failed!${RESET}" >&2
  echo -e "${YELLOW}Services and Nginx were deployed, but ESP32 was NOT updated. Check UART/GPIO wiring and retry.${RESET}" >&2
  echo "" >&2
  exit 1
fi
