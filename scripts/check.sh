#!/usr/bin/env bash
# Read-only health check. Run on the Pi:  bash scripts/check.sh
# It does not replace the leak tests in README.md.
echo "--- NETWORK (expect wlan0 10.42.0.1, eth0 and tun0 with an address)"
ip -br -4 a
echo "--- SERVICES (expect active x3)"
for s in openvpn-client@nord nftables vpnwifi; do
  echo "$s: $(systemctl is-active "$s")"
done
echo "--- FIREWALL (expect 'policy drop')"
sudo nft list chain inet vpnonly forward
echo "--- NAT (expect one masquerade line)"
sudo nft list ruleset | grep -i masquerade
echo "--- FORWARDING (expect 1 and 1)"
sysctl net.ipv4.ip_forward net.ipv4.conf.tun0.forwarding
echo "--- VPN TEST (expect replies)"
ping -c 3 -I tun0 103.86.96.100
echo "--- PUBLIC IP THROUGH THE VPN (must NOT be your real one)"
curl -4 -m 15 -s --interface tun0 https://ifconfig.me; echo
echo "--- WIFI SECURITY (expect wpa-psk, rsn, ccmp, ccmp, pmf 1)"
nmcli -f 802-11-wireless-security con show vpnwifi | grep -E 'key-mgmt|proto|pairwise|group|pmf'
echo "--- RECENT PHONE/DEVICE JOINS (DHCPACK = joined)"
sudo journalctl -b --since "-30 min" --no-pager | grep dnsmasq-dhcp | tail -15
echo "--- LAST VPN LOG LINES"
sudo journalctl -u openvpn-client@nord -n 10 --no-pager
