# pivpn: a NordVPN-only Wi-Fi on a Raspberry Pi Zero 2 W

A Pi that plugs into the home network by cable and broadcasts a second Wi-Fi, **Wifi-Germain-PI**. Anything on Wifi-Germain-PI reaches the internet through NordVPN or not at all.

Set up and first connected on 7 December 2026.

```text
phone / TV --Wi-Fi--> [wlan0  Pi  eth0] --cable--> Deco X1500 --> internet
                           |                                        |
                           +------ tun0: encrypted tunnel ------> NordVPN
```

| Failure | What should happen |
|---|---|
| NordVPN drops | Wifi-Germain-PI devices lose internet; the real IP is not used |
| Firewall doesn't load | Wifi-Germain-PI doesn't start |
| Pi loses power | Wifi-Germain-PI disappears |

## Values used

| Thing | Value |
|---|---|
| Pi hostname / user | `pivpn` / `omirete` |
| Pi address on the home network | `192.168.1.140` (assigned by DHCP, may change) |
| VPN Wi-Fi name | `Wifi-Germain-PI` (2.4 GHz only) |
| Wifi-Germain-PI addresses | `10.42.0.x`; the Pi is `10.42.0.1` |

No passwords are stored in this repo. Keep the Wi-Fi password in a password manager. The NordVPN [service credentials](https://my.nordaccount.com/dashboard/nordvpn/manual-configuration/service-credentials/) can always be found in Nord Account; a local copy can go in `.env`, which git ignores and the Pi doesn't read.

## What's in this repo

| File | Where it goes on the Pi |
|---|---|
| `config/nftables.conf` | `/etc/nftables.conf` (leak protection) |
| `config/dns.conf` | `/etc/NetworkManager/dnsmasq-shared.d/dns.conf` |
| `config/vpnwifi.service` | `/etc/systemd/system/vpnwifi.service` |
| `scripts/check.sh` | Run it when something seems wrong |
| `ui/` | The `http://vpn.local` page; installed by `ui/install.sh` |
| `AGENTS.md` | Stays here: instructions for AI coding assistants |

## Hardware

- Raspberry Pi Zero 2 W, microSD card (8 GB+) and a 5 V 2.5 A supply
- UGREEN USB 3.0 Ethernet adapter, plus a micro-USB OTG adapter
- Ethernet cable to any Deco

## Setup

Do the steps in order and don't continue if a check fails.

### 1. Write the SD card

In Raspberry Pi Imager choose **Raspberry Pi OS Lite (64-bit)**. Set hostname `pivpn`, user `omirete` and a password, and enable SSH. **Leave Wi-Fi blank**: the Pi's only radio is needed for Wifi-Germain-PI.

Plug the Ethernet adapter into the Pi's **USB** port (not PWR IN), cable it to a Deco and power on. Wait about 3 minutes.

### 2. Get the NordVPN file and copy it to the Pi

Log in to Nord Account, then:

- From [Server recommendation](https://my.nordaccount.com/dashboard/nordvpn/manual-configuration/server-recommendation/), download an **OpenVPN UDP** file for the country you want. Save it in this folder as `nord.ovpn` (git ignores it).
- Open [Service credentials](https://my.nordaccount.com/dashboard/nordvpn/manual-configuration/service-credentials/) and keep it open for step 5. These are not your email and password, and 2FA doesn't affect them.

In PowerShell on the PC:

```powershell
cd C:\git-projects\pivpn
scp nord.ovpn omirete@pivpn.local:
ssh omirete@pivpn.local
```

`scp` copies the file to the Pi over SSH; the final `:` means "into my home folder". Or skip it and paste the file's contents with `sudo nano /etc/openvpn/client/nord.conf` in step 5, instead of the `sudo cp` line. If `pivpn.local` isn't found, use the Pi's IP address from the Deco app.

**Everything below runs on the Pi.**

### 3. Check the cable connection

```bash
ip -br a
```

`eth0` must have an address and `wlan0` must **not** have an IPv4 one. Otherwise you're connected over Wi-Fi and would lose the session in step 7.

### 4. Install the software

```bash
sudo raspi-config nonint do_wifi_country ES
sudo apt update
sudo apt install -y openvpn nftables dnsmasq-base curl git
git clone https://github.com/omirete/pivpn.git ~/pivpn
curl -4 https://ifconfig.me; echo
```

This sets Spain's Wi-Fi rules and installs the VPN, the firewall, the tool that gives devices addresses, an IP checker and git, then downloads this repo to `~/pivpn` (GitHub asks you to log in if the repo is private). The last line shows your **real IP**. Note it: it must never appear on Wifi-Germain-PI.

### 5. Start NordVPN

Create the login file, with the [service](https://my.nordaccount.com/dashboard/nordvpn/manual-configuration/service-credentials/) **username on line 1** and **password on line 2**. Save with Ctrl+O, Enter, Ctrl+X.

```bash
sudo nano /etc/openvpn/client/auth.txt
```

```bash
sudo chmod 600 /etc/openvpn/client/auth.txt
sudo cp ~/nord.ovpn /etc/openvpn/client/nord.conf
sudo sed -i -e 's/\r$//' \
  -e 's|^auth-user-pass.*|auth-user-pass /etc/openvpn/client/auth.txt|' \
  -e 's|^dev tun.*|dev tun0|' \
  -e 's|^ping-restart.*|ping-restart 60|' /etc/openvpn/client/nord.conf
sudo systemctl enable --now openvpn-client@nord
sleep 15; curl -4 https://ifconfig.me; echo
```

`sed` makes the VPN log in by itself, fixes the tunnel's name as `tun0` (the firewall depends on it) and turns on reconnection. Nord's server then sets the actual reconnect time, 180 seconds.

**Check:** the IP must differ from step 4.

### 6. Add the leak protection

```bash
sudo install -m 644 ~/pivpn/config/nftables.conf /etc/nftables.conf
sudo install -D -m 644 ~/pivpn/config/dns.conf /etc/NetworkManager/dnsmasq-shared.d/dns.conf
sudo systemctl enable nftables
sudo systemctl restart nftables
sudo nft list chain inet vpnonly forward
```

This installs the firewall and tells devices to use Nord's DNS.

**Check:** the output must include `policy drop`.

### 7. Create the Wi-Fi

Type the Wifi-Germain-PI password you want (8+ characters; it stays invisible):

```bash
read -rsp "Wi-Fi password: " WIFIPASS; echo
```

```bash
sudo nmcli con add type wifi ifname wlan0 con-name vpnwifi ssid "Wifi-Germain-PI" autoconnect no
sudo nmcli con modify vpnwifi 802-11-wireless.mode ap 802-11-wireless.band bg \
  ipv4.method shared ipv6.method disabled \
  wifi-sec.key-mgmt wpa-psk wifi-sec.psk "$WIFIPASS" \
  wifi-sec.proto rsn wifi-sec.pairwise ccmp wifi-sec.group ccmp wifi-sec.pmf 1
sudo install -m 644 ~/pivpn/config/vpnwifi.service /etc/systemd/system/vpnwifi.service
sudo systemctl daemon-reload
sudo systemctl enable vpnwifi
sudo reboot
```

The hotspot has `autoconnect no`, so only `vpnwifi.service` starts it, after checking that the firewall is loaded. Wifi-Germain-PI should appear in 2–3 minutes.

### 8. Test for leaks

Use a phone with **mobile data off and the normal Wi-Fi forgotten**. SSH in from a computer on the normal Wi-Fi.

| | Test | Run on the Pi | The phone must show |
|---|---|---|---|
| [ ] | Normal | nothing | ipleak.net: Nord's IP, never yours, and never your provider's DNS |
| [ ] | VPN fails | `sudo systemctl stop openvpn-client@nord` | No internet |
| [ ] | VPN returns | `sudo systemctl start openvpn-client@nord` | Nord's IP |
| [ ] | Firewall fails | `sudo systemctl stop nftables` | Wifi-Germain-PI disappears |
| [ ] | Restart | `sudo reboot` | Wifi-Germain-PI returns with Nord's IP |

**Don't rely on it until all five pass.** Repeat after any change or system update.

### 9. Add the country page (optional)

A page for changing country from any device on Wifi-Germain-PI. On the Pi:

```bash
cd ~/pivpn && git pull
sudo bash ~/pivpn/ui/install.sh
```

Then, on Wifi-Germain-PI, open `http://vpn.local`. If the name doesn't work, use `http://10.42.0.1`, which is the same page. To update it, push the changes from the PC and run the same commands again.

- **How it works:** it asks NordVPN's public server list for a good server in that country, connects, and goes back to the previous server if that fails. No file per country is needed.
- **Leaks:** it doesn't change the firewall. While switching, devices have no internet.
- **Who can use it:** anyone on Wifi-Germain-PI. There's no password, and it can't be opened from the normal Wi-Fi.
- **From the command line:** `sudo vpn-country set AR`, `sudo vpn-country status`, `sudo vpn-country devices`.
- **Connected devices:** the page lists what's on Wifi-Germain-PI now, with each device's name, address and time connected. Anyone on that Wi-Fi can see the list.
- **If a country never connects:** download its UDP file from NordVPN and save it on the Pi as `/etc/openvpn/client/countries/AR.conf` (two-letter code). The page will use that instead.

**Test:** switch country twice with the phone set up as in step 8. ipleak.net must never show your real IP.

## Everyday tasks

**Change country:** use `http://vpn.local` (step 9).

**Change server by hand:** download another UDP file from [Server recommendation](https://my.nordaccount.com/dashboard/nordvpn/manual-configuration/server-recommendation/) as `nord.ovpn`, copy it with `scp nord.ovpn omirete@pivpn.local:`, then on the Pi:

```bash
sudo cp ~/nord.ovpn /etc/openvpn/client/nord.conf
sudo sed -i -e 's/\r$//' \
  -e 's|^auth-user-pass.*|auth-user-pass /etc/openvpn/client/auth.txt|' \
  -e 's|^dev tun.*|dev tun0|' \
  -e 's|^ping-restart.*|ping-restart 60|' /etc/openvpn/client/nord.conf
sudo systemctl restart openvpn-client@nord
```

**Change the Wi-Fi password:** run the first line, type it, then run the rest:

```bash
read -rsp "Wi-Fi password: " WIFIPASS; echo
```

```bash
sudo nmcli con modify vpnwifi wifi-sec.psk "$WIFIPASS"
sudo systemctl restart vpnwifi
```

**Update the Pi:** `sudo apt update && sudo apt full-upgrade -y && sudo reboot`, then repeat step 8.

## Troubleshooting

Start with `bash ~/pivpn/scripts/check.sh`. It changes nothing. Hide public IPs before sharing its output.

| Symptom | Likely cause and fix |
|---|---|
| Phone shows "Saved" and returns to the normal Wi-Fi | If `check.sh` shows no `DHCPACK`, it isn't joining: check the password and the security settings (below). If it does, it joined but has no internet: check the VPN |
| Connected, no internet | VPN down. See `sudo journalctl -u openvpn-client@nord -n 30`. The server may be retired: [get another](https://my.nordaccount.com/dashboard/nordvpn/manual-configuration/server-recommendation/) |
| `vpn.local` doesn't open | Try `http://10.42.0.1`. If that fails too: `systemctl status vpnui vpn-local`. Private or secure DNS on the device can block `.local` names |
| `AUTH_FAILED` in the VPN log | Wrong credentials. Use the [service ones](https://my.nordaccount.com/dashboard/nordvpn/manual-configuration/service-credentials/) |
| Wifi-Germain-PI doesn't appear | `systemctl status nftables vpnwifi`. It stays off on purpose if the firewall fails |

**What happened to us:** the phone saw Wifi-Germain-PI but wouldn't join. The VPN, NAT and forwarding were fine, and there was no `DHCPACK`, so it was failing at the Wi-Fi itself. Forcing WPA2 (`rsn`/`ccmp`) and turning off PMF fixed it. Step 7 already includes this; to apply it to an older setup:

```bash
sudo nmcli con modify vpnwifi wifi-sec.proto rsn wifi-sec.pairwise ccmp wifi-sec.group ccmp wifi-sec.pmf 1
sudo systemctl restart vpnwifi
```

## Why it's built this way

- **A separate device:** the Deco X1500 has no VPN client.
- **OpenVPN, not the NordVPN app:** the app manages its own firewall and blocks sharing by default, which could clash with ours. The cost is less speed and changing servers by hand.
- **Firewall blocks by default:** only `wlan0` to `tun0` is allowed, so if the tunnel fails there's no other route.
- **Wi-Fi depends on the firewall:** without `vpnwifi.service`, a firewall that failed to load could have let traffic out over the real connection.
- **Nord's DNS, and the Pi's DNS blocked:** the Pi itself uses the internet provider's DNS, which would reveal the sites you look up.
- **PMF off:** someone within Wi-Fi range could kick devices off Wifi-Germain-PI. The Wi-Fi is still encrypted.

## Limits

- **Your device can leave Wifi-Germain-PI.** If it drops, a phone may switch to mobile data or the normal Wi-Fi and use the real IP. On devices that matter, forget the normal Wi-Fi, turn mobile data off and unplug Ethernet.
- GPS and signed-in accounts can still reveal who or where you are.
- Expect roughly 20–40 Mbps (estimate, not measured), and range only around the Pi.
- Wifi-Germain-PI devices can't reach devices on the home network.

## Sources

- [NordVPN: manual OpenVPN on Linux](https://support.nordvpn.com/hc/en-us/articles/20164827795345)
- [NordVPN: OpenVPN auto-connect](https://support.nordvpn.com/hc/en-us/articles/20285620014353-How-to-set-up-OpenVPN-auto-connect-on-Linux)
- [nftables: chains and drop rules](https://wiki.nftables.org/wiki-nftables/index.php/Configuring_chains)
- [Hotspot on current Raspberry Pi OS](https://signag.github.io/raspi-cam-srv/4.6/bp_Hotspot_Trixie)
- [Phones failing to join a Linux hotspot: PMF](https://forums.opensuse.org/t/laptop-as-wifi-ap-and-some-android-ohone-can-not-connected-how-did-i-solve-the-problem/191083)
- [Deco X1500 has no VPN client](https://community.tp-link.com/en/home/forum/topic/737796)
