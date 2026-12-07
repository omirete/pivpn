#!/usr/bin/env bash
# Installs or updates the country page. Run on the Pi:  sudo bash ~/pivpn/ui/install.sh
# It doesn't change the firewall, the Wi-Fi or the current VPN connection.
set -euo pipefail
cd "$(dirname "$0")"
die() { echo "STOPPED: $*" >&2; exit 1; }

[ "$(id -u)" = 0 ] || die "run it with sudo"
CONF=/etc/openvpn/client/nord.conf
[ -f "$CONF" ] || die "$CONF is missing; finish the main setup first"
grep -qx 'dev tun0' "$CONF" || die "$CONF doesn't contain 'dev tun0'; see step 5 of README.md"
nft list chain inet vpnonly forward | grep -q 'policy drop' || die "the firewall isn't loaded"

apt-get install -y avahi-daemon avahi-utils iputils-ping iw
id vpnui >/dev/null 2>&1 || useradd --system --no-create-home --shell /usr/sbin/nologin vpnui
[ -f /etc/openvpn/client/base.conf ] || install -m 600 "$CONF" /etc/openvpn/client/base.conf

visudo -cqf vpnui.sudoers || die "the sudo rules are invalid"
install -m 755 vpn-country /usr/local/sbin/vpn-country
install -m 440 vpnui.sudoers /etc/sudoers.d/vpnui
install -D -m 644 vpnui.py /opt/vpnui/vpnui.py
install -D -m 644 index.html /opt/vpnui/index.html
install -m 644 vpnui.service vpn-local.service /etc/systemd/system/
systemctl daemon-reload
systemctl enable vpnui vpn-local
systemctl restart vpnui vpn-local

sleep 3
echo "--- SERVICES (expect active x2)"
systemctl is-active vpnui vpn-local || true
echo "--- CURRENT"
vpn-country status
echo "--- COUNTRIES AVAILABLE (expect more than 0)"
vpn-country list | python3 -c 'import json,sys; print(len(json.load(sys.stdin)))'
echo "--- DEVICES ON THE WI-FI"
vpn-country devices
echo "Done. On the VPN Wi-Fi, open http://vpn.local or http://10.42.0.1"
