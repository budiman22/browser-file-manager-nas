#!/usr/bin/env python3
"""Publish nama lokal (default: c-kom.local) via mDNS (zeroconf).

Supaya File Manager bisa dibuka lewat http://<nama>:8080
dari HP/laptop di Wi-Fi yang sama, tanpa ketik IP.
Jalan sebagai user biasa (tanpa sudo), di interface LAN saja.

Konfigurasi lewat environment:
  MDNS_NAME — nama host yang dipublish (default: c-kom.local)
  MDNS_IP   — IP LAN yang dipublish (default: deteksi otomatis)
  MDNS_PORT — port (default: 8080)

Butuh: pip install zeroconf
"""
import os
import socket
import time
from zeroconf import Zeroconf, ServiceInfo


def detect_lan_ip():
    """Deteksi IP LAN mesin tanpa mengirim data (socket UDP, tidak terhubung)."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


MDNS_NAME = os.environ.get("MDNS_NAME", "c-kom.local")
LAN_IP = os.environ.get("MDNS_IP", "") or detect_lan_ip()
PORT = int(os.environ.get("MDNS_PORT", "8080"))

info = ServiceInfo(
    "_http._tcp.local.",
    "C-Kom File Manager._http._tcp.local.",
    addresses=[socket.inet_aton(LAN_IP)],
    port=PORT,
    server=f"{MDNS_NAME}.",
    properties={"path": "/"},
)

zc = Zeroconf(interfaces=[LAN_IP])
print(f"mDNS: mendaftarkan {MDNS_NAME} -> {LAN_IP}", flush=True)
zc.register_service(info)
print(f"mDNS: {MDNS_NAME} aktif (http://{MDNS_NAME}:{PORT})", flush=True)
try:
    while True:
        time.sleep(3600)
except KeyboardInterrupt:
    pass
finally:
    zc.unregister_service(info)
    zc.close()
