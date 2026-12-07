# AGENTS.md

Docs and config for a Raspberry Pi Zero 2 W that broadcasts a Wi-Fi network (`Wifi-Germain-PI`) whose traffic leaves only through NordVPN (OpenVPN). The only code is a small web page (`ui/`) for changing country. `README.md` is the full guide; read it before changing anything.

**The one rule: a Wi-Fi client's traffic must never leave through the real connection.** If something fails, clients lose internet. When speed or convenience conflicts with this, this wins.

## Layout

| Path | Deployed on the Pi as |
|---|---|
| `config/nftables.conf` | `/etc/nftables.conf` |
| `config/dns.conf` | `/etc/NetworkManager/dnsmasq-shared.d/dns.conf` |
| `config/vpnwifi.service` | `/etc/systemd/system/vpnwifi.service` |
| `scripts/check.sh` | `~/pivpn/scripts/check.sh` (read-only health check) |
| `ui/` | Installed by `sudo bash ~/pivpn/ui/install.sh`: `/usr/local/sbin/vpn-country`, `/opt/vpnui/`, two services and a sudo rule |

Not in the repo, only on the Pi: `/etc/openvpn/client/nord.conf`, `/etc/openvpn/client/auth.txt`, and the NetworkManager profile `vpnwifi`.

The repo is at `C:\git-projects\pivpn` on the PC and `~/pivpn` on the Pi. Editing a file here does **not** change the Pi: it has to be pushed, pulled on the Pi, and installed to the paths above. Say so, and give the commands.

## Names that must stay in sync

- Interfaces: `wlan0` (clients), `eth0` (real internet), `tun0` (VPN). The firewall matches on these names, and `dev tun0` in `nord.conf` is what guarantees the last one.
- `vpnwifi` is both the NetworkManager profile and the systemd service.
- `inet vpnonly` / `forward` is the firewall chain that `vpnwifi.service` checks before starting the Wi-Fi.
- OpenVPN runs as `openvpn-client@nord`.

## Don't break these

- `forward` stays `policy drop`, allowing only `wlan0` -> `tun0` and its replies. Never add a `wlan0` -> `eth0` rule, even to debug.
- `vpnwifi` keeps `autoconnect no`. Only `vpnwifi.service` starts it, and it keeps both `Requires=` and `After=` on `nftables.service`. Otherwise the Wi-Fi could start without a firewall.
- Clients get Nord's DNS, and port 53 on the Pi stays blocked from `wlan0`: the Pi's own resolver is the ISP's.
- IPv6 stays disabled on the hotspot.
- Wi-Fi security stays `rsn` / `ccmp` / `pmf 1`. With the defaults, the owner's phone couldn't join.
- Don't switch to the NordVPN app without asking: it manages its own firewall and routing.

### The country page (`ui/`)

- `vpnui.py` is unprivileged. Its only root access is `vpn-country status`, `list`, `devices` and `set XX`, through `vpnui.sudoers`. Don't widen that.
- `vpn-country` rebuilds every config from an allowlist and always writes `dev tun0`. OpenVPN runs as root and some directives execute programs, so never pass a downloaded file through as is.
- It must not touch the firewall. It listens only on `10.42.0.1` and checks the client address, the `Host` header and, for changes, `X-Vpnui`.
- Python standard library only; no external assets in the page. Device names are chosen by the devices, so only ever show them with `textContent`.

## Secrets

Never read, print or commit `.env`, `auth.txt` or `*.nmconnection`. Don't ask for credentials in chat; have the owner type them on the Pi. Don't put public IPs in the repo.

`.env` is the owner's own backup of the NordVPN service credentials. Nothing reads it.

## Working on the Pi

- Access: `ssh omirete@pivpn.local` from the home network. The PC runs Windows, so commands for it must work in PowerShell.
- **Ask before changing anything on the Pi.** Read-only commands are fine.
- Diagnose before fixing: run `bash ~/pivpn/scripts/check.sh`, then change one thing at a time.
- SSH comes in over `eth0`. Don't filter `input` there or touch the `eth0` profile without a way back in: the Pi has no screen.
- Restarting `nftables` by hand flushes NetworkManager's NAT rules too. `vpnwifi` restarts with it and recreates them; if clients have no internet afterwards, run `sudo systemctl restart vpnwifi`.

## Checking a change

On Linux:

```bash
bash -n scripts/check.sh
bash -n ui/install.sh
python3 -m py_compile ui/vpnui.py
sudo nft -c -f config/nftables.conf
```

These only check syntax. Any change to the firewall, DNS, VPN or Wi-Fi also needs the leak tests in step 8 of `README.md`, run by the owner with a phone. Don't say it is leak-proof without those results. As of 7 December 2026 they had not been confirmed.

## Conventions

- LF line endings (`.gitattributes` enforces this); CRLF breaks these files on Linux.
- Update `README.md` in the same change as any config. Explain what each command does, in plain words, and say what hasn't been tested.
- SI units, prices in euros, and link sources for factual claims.
- Keep it simple: no new packages or services on the Pi unless needed (512 MB of RAM).
