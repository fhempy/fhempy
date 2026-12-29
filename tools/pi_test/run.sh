#!/bin/bash
# Boots the real Raspberry Pi OS Lite on an emulated Raspberry Pi and runs the installer.
# run.sh <arm64|armhf> <ref>
ARCH=$1 REF=$2
HERE=$(cd "$(dirname "$0")" && pwd)
mkdir -p out && cd out || exit 1
say() { printf '\n######## %s %s\n' "$(date +%T)" "$*"; }
SSH=(ssh -q -p 2222 -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o ConnectTimeout=20 -o ServerAliveInterval=30 -o ServerAliveCountMax=20 -i key -l pi 127.0.0.1)
on_pi() { timeout 300 "${SSH[@]}" "$@"; }
# sudo asks for a password, so everything that needs root goes in as root
on_root() { timeout 300 "${SSH[@]:0:${#SSH[@]}-3}" root@127.0.0.1 "$@"; }

say "image"
curl -fsSL -o image.xz -w '%{url_effective}\n' "https://downloads.raspberrypi.com/raspios_lite_${ARCH}_latest" || exit 1
xz -d --stdout image.xz >../pi.img && rm image.xz
truncate -s 8G ../pi.img
sudo parted -s ../pi.img resizepart 2 100%
LOOP=$(sudo losetup -Pf --show ../pi.img)
sudo e2fsck -fp "${LOOP}p2"
sudo resize2fs "${LOOP}p2"
mkdir -p boot root
sudo mount "${LOOP}p1" boot && sudo mount "${LOOP}p2" root || exit 1
# the 32-bit system uses the 64-bit kernel on a Raspberry Pi 3, too
QEMU=(qemu-system-aarch64 -M raspi3b) CONSOLE=ttyAMA1 KERNEL=kernel8.img DTB=bcm2710-rpi-3-b.dtb
cat boot/config.txt | grep -v '^#\|^$'
sudo cp "boot/$KERNEL" "boot/$DTB" .. && sudo chmod a+r "../$KERNEL" "../$DTB"
cat boot/cmdline.txt; cat root/etc/rpi-issue; grep PRETTY root/etc/os-release
sudo ls root/etc/sudoers.d; sudo cat root/etc/sudoers.d/010* 2>/dev/null
grep '^pi:' root/etc/passwd || echo "no user pi"
# what Raspberry Pi Imager does: user, password, SSH
ssh-keygen -q -t ed25519 -N '' -f key
sudo sed -i "s|^pi:[^:]*:|pi:$(openssl passwd -6 raspberry):|" root/etc/shadow
# Imager sets the shell too, it's nologin until the user is set up
sudo sed -i 's|^\(pi:.*:\)[^:]*$|\1/bin/bash|' root/etc/passwd
grep -E '^(sudo|gpio|adm|netdev):' root/etc/group; ls -la root/home root/home/pi
sudo sed -i -E '/^(sudo|gpio|adm|netdev):/{/pi/!s/$/,pi/;s/:,pi/:pi/}' root/etc/group
sudo install -d -m 0755 -o 1000 -g 1000 root/home/pi
# QEMU resets at once when the watchdog is started
sudo mkdir -p root/etc/systemd/system.conf.d; ls root/etc/systemd/system.conf.d root/usr/lib/systemd/system.conf.d
printf '[Manager]\nRuntimeWatchdogSec=0\nRebootWatchdogSec=0\nDefaultDeviceTimeoutSec=900\n' | sudo tee root/etc/systemd/system.conf.d/zz-test.conf
# the network card of QEMU is a USB one, which the system takes for a direct
# connection to a computer without DHCP
printf '%s\n' '[connection]' id=qemu type=ethernet interface-name=usb0 autoconnect-priority=100 '[ipv4]' method=manual \
  address1=10.0.2.15/24,10.0.2.2 'dns=10.0.2.3;' '[ipv6]' method=disabled |
  sudo tee root/etc/NetworkManager/system-connections/qemu.nmconnection
sudo chmod 0600 root/etc/NetworkManager/system-connections/qemu.nmconnection
# and once more without NetworkManager, in case it changes its mind
sudo tee root/etc/systemd/system/qemu-net.service >/dev/null <<'EOF'
[Unit]
DefaultDependencies=no
After=local-fs.target
[Service]
ExecStart=/bin/bash -c 'while true; do for d in /sys/class/net/*; do d=$${d##*/}; [[ $$d == lo ]] && continue; ip addr show dev $$d | grep -q 10.0.2.15 || { echo "address for $$d"; ip link set $$d up; ip addr add 10.0.2.15/24 dev $$d; }; ip route show default | grep -q 10.0.2.2 || ip route add default via 10.0.2.2 dev $$d; done; grep -q nameserver /etc/resolv.conf || echo nameserver 10.0.2.3 >>/etc/resolv.conf; sleep 5; done'
[Install]
WantedBy=sysinit.target
EOF
sudo systemctl --root "$PWD/root" enable qemu-net
sudo mkdir -p root/var/log/journal root/etc/systemd/journald.conf.d
printf '[Journal]\nStorage=persistent\n' | sudo tee root/etc/systemd/journald.conf.d/test.conf
sudo install -d -m 0700 -o 1000 -g 1000 root/home/pi/.ssh
sudo install -m 0600 -o 1000 -g 1000 key.pub root/home/pi/.ssh/authorized_keys
sudo install -d -m 0700 root/root/.ssh
sudo install -m 0600 key.pub root/root/.ssh/authorized_keys
sudo ssh-keygen -A -f root
sudo systemctl --root "$PWD/root" enable ssh
sudo systemctl --root "$PWD/root" mask userconfig regenerate_ssh_host_keys sshswitch
[[ -d root/etc/cloud ]] && sudo touch root/etc/cloud/cloud-init.disabled
sudo umount boot root; sudo losetup -d "$LOOP"

say "boot"
(while true; do
  "${QEMU[@]}" -m 1G -smp 4 -kernel "../$KERNEL" -dtb "../$DTB" -drive file=../pi.img,if=sd,format=raw,cache=unsafe \
    -append "rw earlycon=pl011,mmio32,0x3f201000 console=$CONSOLE,115200 systemd.show_status=1 systemd.watchdog_sec=0 root=/dev/mmcblk0p2 rootfstype=ext4 rootwait dwc_otg.lpm_enable=0 dwc_otg.fiq_fsm_enable=0 systemd.default_timeout_start_sec=600 systemd.default_device_timeout_sec=900" \
    -display none -serial "file:serial.$(date +%s).log" -monitor none -no-reboot \
    -usb -device usb-net,netdev=n0 -netdev user,id=n0,hostfwd=tcp:127.0.0.1:2222-:22,hostfwd=tcp:127.0.0.1:8083-:8083
  sleep 2
  [[ -e stop ]] && break
done) >qemu.log 2>&1 &
serial() { tail -c 6000 "$(ls serial.* | tail -n 1)" | tr -d '\r' | grep -v 'usbnet: failed' | tail -n 50; }
wait_ssh() {
  local i try
  for try in 1 2 3; do
    for ((i = 0; i < 40; i++)); do
      timeout 15 "${SSH[@]}" true 2>/dev/null && { echo "SSH answers, start $try"; return 0; }
      sleep 5
      ((i % 10 == 9)) && { echo "---- $(date +%T) no SSH yet"; ls -la serial.*; serial | tail -n 12; }
    done
    say "NO SSH, switching the power off and on"
    serial; ps aux | grep '[q]emu-system' | cut -c1-120
    sudo pkill qemu-system; sleep 10
  done
  touch stop; sudo pkill qemu-system; sleep 5
  sudo losetup -Pf --show ../pi.img >loop; sudo mount "$(cat loop)p2" root
  sudo journalctl -D root/var/log/journal --no-pager -o short-monotonic | grep -v kernel: | cut -c1-200 | tail -n 250
  return 1
}
wait_ssh || exit 1
say "running"
on_pi 'tr -d "\0" </proc/device-tree/model; echo; uname -a; dpkg --print-architecture; free -m; df -h /; date; timedatectl; locale; sudo -n true && echo "sudo without password"; ip -br a; systemctl --failed --no-pager'

show() { python3 "$HERE/show.py" "$1" 84 40; }
say "first run, new system"
LINE="curl -fsSL https://raw.githubusercontent.com/fhempy/fhempy/$REF/install.sh | bash"
INPUTS='[["password for pi:","raspberry\n"]]' python3 "$HERE/rec.py" new.json 84 40 9000 "${SSH[@]}" -tt "$LINE"
RET=$?
show new.json
on_pi 'cat /var/log/fhempy-install.log' >install1.log
grep -n '^=====\|FAILED\|rror' install1.log | head -60
[[ $RET == 0 ]] || { tail -n 80 install1.log; exit 1; }
PASSWORD=$(show new.json | sed -n 's/.*Pass\(word\|wort\) *\([a-z0-9-]*\) .*/\2/p')
FAILED=0
check() { if on_root "$2" >check.txt 2>&1; then echo "OK   $1"; else echo "FAIL $1"; FAILED=1; fi; sed 's/^/       /' check.txt | head -20; }
web() { curl -s -m 60 -u "fhem:$PASSWORD" "$@"; }
fhem() {
  local token
  token=$(web -D - -o /dev/null 'http://127.0.0.1:8083/fhem?XHR=1' | tr -d '\r' | sed -n 's/^X-FHEM-csrfToken: *//Ip')
  web --data-urlencode "cmd=$1" --data-urlencode "fwcsrf=$token" -d XHR=1 http://127.0.0.1:8083/fhem
}
checks() {
  check "FHEM is active" 'systemctl is-active fhem'
  check "sudoers valid" 'visudo -c'
  check "no half installed packages" 'test -z "$(dpkg --audit)" && apt-get check -qq'
  check "Bluetooth permissions" 'P=$(pgrep -o -f fhem.pl); grep CapEff /proc/$P/status; runuser -u fhem id; test "$(systemctl show fhem -p AmbientCapabilities --value | wc -w)" -ge 2'
  check "fhempy runs as fhem, not root" 'ps -eo user:12,rss,args | grep "[f]hempy" | cut -c1-150; ! ps -eo user,args | grep "[f]hempy" | grep -q ^root'
  check "memory" 'free -m; swapon --show'
  check "failed services" 'systemctl --failed --no-pager'
  echo "web without password: $(curl -s -m 60 -o /dev/null -w '%{http_code}' http://127.0.0.1:8083/fhem) (401 expected)"
  for i in $(seq 60); do [[ -n "$(fhem '{ReadingsVal("fhempy_local","version","")}')" ]] && break; sleep 10; done
  echo "fhempy version: $(fhem '{ReadingsVal("fhempy_local","version","")}') state: $(fhem '{ReadingsVal("fhempy_local","state","")}')"
  for i in $(seq 60); do web http://127.0.0.1:8083/fhem | grep -q fresh_ui && break; sleep 10; done
  if web http://127.0.0.1:8083/fhem | grep -q fresh_ui; then echo "OK   Fresh UI"; else echo "FAIL Fresh UI"; FAILED=1; fi
  echo "unsaved changes: $(fhem '{int(@main::structChangeHist)}')"
  echo "devices: $(fhem '{join(" ", sort keys %defs)}')"
  for d in fresh_ui fhempy_start fhempy_discovery; do echo "$d: $(fhem "{ReadingsVal(\"$d\",\"state\",\"-\")}")"; done
}
say "checks after the installation"
checks
on_root 'tail -n 60 /opt/fhem/log/fhem-*.log; tail -n 60 /opt/fhem/log/fhempy-*.log' | cut -c1-220

say "reboot"
BOOT=$(on_pi 'cat /proc/sys/kernel/random/boot_id')
on_root 'systemctl reboot'; sleep 60
wait_ssh || exit 1
BOOT2=$(on_pi 'cat /proc/sys/kernel/random/boot_id')
if [[ -n "$BOOT" && -n "$BOOT2" && "$BOOT" != "$BOOT2" ]]; then echo "OK   rebooted"; else echo "FAIL not rebooted: $BOOT $BOOT2"; FAILED=1; fi
on_pi 'uptime; for i in $(seq 60); do systemctl is-active -q fhem && break; sleep 5; done'
checks

say "second run, existing FHEM with password, Fresh UI switched off before"
fhem 'delete fresh_ui'; fhem save
PID=$(on_pi 'systemctl show fhem -p MainPID --value')
(while sleep 90; do echo "---- $(date +%T)"; show again.json | grep -v '^$'; on_root 'tail -n 5 /var/log/fhempy-install.log' | cut -c1-200; done) &
WATCH=$!
INPUTS='[["password for pi:","raspberry\n"],["User:","fhem\n"],["Password:","'$PASSWORD'\n"],["[Y/n]","\n"]]' \
  python3 "$HERE/rec.py" again.json 84 40 1500 "${SSH[@]}" -tt "$LINE" || FAILED=1
kill $WATCH
show again.json
[[ "$PID" == "$(on_pi 'systemctl show fhem -p MainPID --value')" ]] && echo "OK   FHEM not restarted" || { echo "FAIL FHEM restarted"; FAILED=1; }
checks
on_pi 'cat /var/log/fhempy-install.log' >install2.log
touch stop; on_root poweroff; sleep 20
say "result: FAILED=$FAILED"
for f in new again; do echo "BEGIN $f"; gzip -9c $f.json | base64 -w 200; echo "END $f"; done
exit $FAILED
