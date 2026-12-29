#!/bin/bash
set -eEuo pipefail
export PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin HOME=/root LANG=C.UTF-8 DEBIAN_FRONTEND=noninteractive INITRD=No
FILES=/mnt/omnidrive
ADDRESS=192.168.4.1

log() { echo "[omni-image] $(cut -d. -f1 /proc/uptime)s $*"; }
save_log() { mount -o remount,rw /mnt && cp /run/omni-install.log /mnt/ && sync; }
config() { mkdir -p "$(dirname "$1")" && printf '%s\n' "${@:2}" >"$1"; }
as_user() { sudo -H -u "$USER_NAME" env PATH="$PATH" CC=gcc "$@"; }
fail() {
  trap - ERR EXIT
  log "FAILED. See omni-install.log on the card. Turn the Pi off and on to try again."
  save_log
  sleep infinity
}

install_system() {
  log "Installing packages"
  echo "$ROBOT_NAME" | tee /etc/hostname >/proc/sys/kernel/hostname
  config /etc/hosts "127.0.0.1 localhost" "$ADDRESS $ROBOT_NAME.local $ROBOT_NAME"
  config /etc/apt/apt.conf.d/omnidrive 'APT::Install-Recommends "false";' 'APT::Sandbox::User "root";'
  apt-get -q -y install "$FILES"/debs/*.deb
  rm -rf /boot/firmware/* /usr/sbin/policy-rc.d /etc/apt/apt.conf.d/docker-* /etc/dpkg/dpkg.cfg.d/docker*
  config /etc/apt/sources.list.d/raspberrypi.list "deb [signed-by=/usr/share/keyrings/raspberrypi-archive-keyring.pgp] https://archive.raspberrypi.com/debian trixie main"
  useradd --create-home --shell /bin/bash --groups sudo,dialout "$USER_NAME"
  echo "$USER_NAME:${USER_PASSWORD:-$WIFI_PASSWORD}" | chpasswd
  as_user mkdir -m 700 "/home/$USER_NAME/.ssh"
  echo "$SSH_KEY" | as_user tee "/home/$USER_NAME/.ssh/authorized_keys"
  systemd-firstboot --force --timezone="$TIMEZONE" --locale=C.UTF-8 --setup-machine-id
  config /etc/systemd/network/10-hotspot.network '[Match]' Name=wlan0 '[Network]' \
    "Address=$ADDRESS/24" ConfigureWithoutCarrier=yes DHCPServer=yes MulticastDNS=yes \
    '[DHCPServer]' PoolOffset=10 PoolSize=100 "DNS=$ADDRESS"
  config /etc/systemd/network/20-ethernet.network '[Match]' Name=eth0 '[Network]' DHCP=yes MulticastDNS=yes
  config /etc/systemd/resolved.conf.d/hotspot.conf '[Resolve]' "DNSStubListenerExtra=$ADDRESS" MulticastDNS=yes
  config /etc/hostapd/hostapd.conf interface=wlan0 driver=nl80211 "ssid=$WIFI_NAME" utf8_ssid=1 \
    "country_code=${WIFI_COUNTRY%% *}" ieee80211d=1 ieee80211n=1 wmm_enabled=1 "channel=$WIFI_CHANNEL" \
    "hw_mode=$([ "$WIFI_CHANNEL" -lt 36 ] && echo g || echo a)" \
    "ignore_broadcast_ssid=$([ "$WIFI_HIDDEN" = yes ] && echo 1 || echo 0)" \
    wpa=2 "wpa_passphrase=$WIFI_PASSWORD" wpa_key_mgmt=WPA-PSK rsn_pairwise=CCMP
  chmod 600 /etc/hostapd/hostapd.conf
  [ "$COMPRESSED_SWAP" = no ] || config /etc/systemd/zram-generator.conf '[zram0]' 'zram-size = ram'
  systemctl unmask hostapd
  systemctl enable systemd-networkd systemd-resolved hostapd
  systemctl disable systemd-networkd-wait-online apt-daily.timer apt-daily-upgrade.timer
  [ "$SSH" = yes ] || systemctl disable ssh
}

install_robot() {
  robot=/home/$USER_NAME/omni-drive
  as_user mkdir "$robot"
  as_user tar -xzf "$FILES/omni-drive.tar.gz" --strip-components=1 --exclude='*/remote_control' -C "$robot"
  tar -xzf "$FILES/python.tar.gz" -C /opt --no-same-owner
  /opt/python/bin/python3.12 -m pip install -q --no-index --find-links "$FILES/wheels" uv
  ln -s /opt/python/bin/{python3.12,uv} /usr/local/bin/
  config /etc/uv/uv.toml 'offline = true'
  for project in deploy lab; do
    log "Installing the Python packages for $project"
    environment=$robot/$project/.venv
    as_user uv venv -q --python python3.12 "$environment"
    sed -nE 's/^([a-z0-9-]+)(==[^ ]+)?.*/\1\2/p' "$FILES/wheels/$project.txt" |
      as_user uv pip install -q --python "$environment" --no-index --no-deps --compile-bytecode \
        --find-links "$FILES/wheels" -r -
    metadata=$(echo "$environment"/lib/python3.12/site-packages/omni_drive-*.dist-info)
    sed -nE 's/^omni-drive @ ([^ ]+).*/{"url":"\1","archive_info":{}}/p' "$FILES/wheels/$project.txt" |
      as_user tee "$metadata/direct_url.json"
  done
  "$robot/deploy/.venv/bin/python" -c 'from cobs.cobs import _cobs_ext'
  log "Setting up OmniDrive"
  SUDO_USER=$USER_NAME bash "$robot/deploy/setup_system.sh"
  SUDO_USER=$USER_NAME bash "$robot/deploy/install.sh"
  rm -rf /etc/uv "/home/$USER_NAME/.cache/uv"
  firmware=$robot/deploy/firmware/bin/omni-drive-firmware-$VERSION.bin
  pending=/var/lib/omni-image/flash-esp32
  as_user install -D -m 644 "$FILES/firmware.bin" "$firmware"
  config "$pending" "$VERSION"
  config /etc/systemd/system/esp-flash.service '[Unit]' 'Description=OmniDrive ESP32 firmware' \
    Before=esp-proxy.service "ConditionPathExists=$pending" '[Service]' Type=oneshot TimeoutStartSec=180 \
    "WorkingDirectory=$robot/deploy" "ExecStart=$robot/deploy/.venv/bin/python -B -m firmware.flash $firmware" \
    "ExecStartPost=/bin/rm $pending" '[Install]' WantedBy=multi-user.target
  systemctl enable esp-flash
  if [ -n "$JUPYTER_PASSWORD" ]; then
    hash=$("$environment/bin/python" -c 'from jupyter_server.auth import passwd; print(passwd(input()))' <<<"$JUPYTER_PASSWORD")
    config /etc/jupyter/jupyter_server_config.json "{\"PasswordIdentityProvider\":{\"hashed_password\":\"$hash\"}}"
  fi
}

if [ "${1:-}" = chroot ]; then
  . "$FILES/settings.env"
  install_system
  install_robot
  exit
fi

mount -t proc proc /proc
mount -t sysfs sysfs /sys
mount -t devtmpfs devtmpfs /dev
mkdir -p /dev/pts /target
mount -t devpts devpts /dev/pts
mount -t tmpfs tmpfs /run
ln -sf /proc/self/fd /dev/fd
exec </dev/console > >(tee -a /run/omni-install.log >/dev/console) 2>&1
trap fail ERR EXIT
log "Installing OmniDrive; this takes a while and ends with a restart"
until boot=$(blkid -L OMNI); do sleep 1; done
mount -o ro "$boot" /mnt
for package in e2fsprogs libext2fs2t64 libcom-err2 fdisk libfdisk1 libreadline8t64; do dpkg-deb -x "$FILES/debs/$package.deb" /; done
root=${boot%1}2
if [ ! -b "$root" ]; then
  log "Creating $root"
  disk=/dev/$(lsblk -no PKNAME "$boot")
  echo ',,L' | sfdisk --no-reread --force --append "$disk"
  partx -u "$disk"
fi
until [ -b "$root" ]; do sleep 1; done
log "Unpacking Debian to $root"
mkfs.ext4 -q -F -E nodiscard "$root"
mount "$root" /target
tar -xzf "$FILES/base.tar.gz" -C /target
for folder in dev proc sys run mnt; do mount --rbind "/$folder" "/target/$folder"; done
cp /init /run/install.sh
chroot /target /bin/bash /run/install.sh chroot

root_id=PARTUUID=$(blkid -s PARTUUID -o value "$root")
config /target/etc/fstab "$root_id / ext4 noatime 0 1" "LABEL=OMNI /boot/firmware vfat noatime 0 2"
sync
mount -o remount,rw /mnt
config /mnt/cmdline.txt "root=$root_id rootfstype=ext4 rootwait fsck.repair=yes console=tty1 net.ifnames=0"
sync
mv "$FILES/config.txt" /mnt/config.txt
sync
rm -rf "$FILES" /mnt/installer.img
log "Installed; restarting"
save_log
for key in s u b; do echo "$key" >/proc/sysrq-trigger && sleep 2; done
