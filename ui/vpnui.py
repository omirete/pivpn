#!/usr/bin/python3 -I
"""The http://vpn.local page. Runs as the unprivileged user 'vpnui'.

It can do one privileged thing: run vpn-country through sudo.
"""
import ipaddress, json, os, re, socket, subprocess, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ADDRESS = ("10.42.0.1", 80)
CLIENTS = ipaddress.ip_network("10.42.0.0/24")
HOSTS = {"vpn.local", "10.42.0.1"}
HELPER = ["sudo", "-n", "/usr/local/sbin/vpn-country"]
PAGE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "index.html")

lock = threading.Lock()
status_lock = threading.Lock()
state = {"switching": "", "error": ""}
cached = {"at": 0.0, "value": {}}
devices_lock = threading.Lock()
devices_cached = {"at": 0.0, "value": []}


def helper(*args, timeout):
    r = subprocess.run(HELPER + list(args), capture_output=True, text=True, timeout=timeout)
    if r.returncode:
        raise RuntimeError((r.stderr.strip() or "something went wrong").splitlines()[-1])
    return json.loads(r.stdout)


def status():
    with status_lock:
        if time.time() - cached["at"] > 2:
            cached["value"] = helper("status", timeout=30)
            cached["at"] = time.time()
        return {**cached["value"], **state}


def devices(viewer):
    with devices_lock:
        if time.time() - devices_cached["at"] > 5:
            devices_cached["value"] = helper("devices", timeout=30)
            devices_cached["at"] = time.time()
        return [{**d, "you": d["ip"] == viewer} for d in devices_cached["value"]]


def run_switch(code):
    error = ""
    try:
        helper("set", code, timeout=400)
    except Exception as e:
        error = str(e)
    with lock:
        cached["at"] = 0.0
        state.update(switching="", error=error)


class Handler(BaseHTTPRequestHandler):
    timeout = 15

    def version_string(self):
        return "vpnui"

    def log_message(self, *args):
        pass

    def reply(self, code, body, kind="application/json"):
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(data)

    def allowed(self):
        # Only Wi-Fi devices, and only under our own name (stops other
        # websites reaching this page through a visitor's browser).
        if (ipaddress.ip_address(self.client_address[0]) in CLIENTS
                and self.headers.get("Host", "").lower().rstrip(".") in HOSTS):
            return True
        self.reply(403, {"error": "not allowed"})
        return False

    def do_GET(self):
        if not self.allowed():
            return
        try:
            if self.path == "/":
                with open(PAGE, "rb") as f:
                    self.reply(200, f.read(), "text/html")
            elif self.path == "/api/status":
                self.reply(200, status())
            elif self.path == "/api/devices":
                self.reply(200, devices(self.client_address[0]))
            elif self.path == "/api/countries":
                self.reply(200, helper("list", timeout=60))
            else:
                self.reply(404, {"error": "not found"})
        except (RuntimeError, ValueError, subprocess.TimeoutExpired) as e:
            self.reply(500, {"error": str(e)})

    def do_POST(self):
        if not self.allowed():
            return
        # Another website can't send this header without permission we never give.
        if self.path != "/api/switch" or self.headers.get("X-Vpnui") != "1":
            return self.reply(403, {"error": "not allowed"})
        try:
            size = int(self.headers.get("Content-Length", "0"))
            code = json.loads(self.rfile.read(size))["code"] if 0 < size < 200 else ""
        except (ValueError, KeyError, TypeError):
            code = ""
        if not isinstance(code, str) or not re.fullmatch(r"[A-Z]{2}", code):
            return self.reply(400, {"error": "unknown country"})
        with lock:
            if state["switching"]:
                return self.reply(409, {"error": "a switch is already in progress"})
            state.update(switching=code, error="")
        threading.Thread(target=run_switch, args=(code,), daemon=True).start()
        self.reply(202, {"switching": code})


class Server(ThreadingHTTPServer):
    daemon_threads = True

    def server_bind(self):
        # IP_FREEBIND: start even if the Wi-Fi isn't up yet.
        self.socket.setsockopt(socket.IPPROTO_IP, 15, 1)
        self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.socket.bind(self.server_address)
        self.server_name, self.server_port = self.server_address


if __name__ == "__main__":
    Server(ADDRESS, Handler).serve_forever()
