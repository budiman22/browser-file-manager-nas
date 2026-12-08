#!/usr/bin/env python3
"""C-Kom File Manager — file manager web lokal untuk server Linux.

Ringan: Python stdlib saja, tanpa database/Docker.
Root dibatasi ke satu folder (default: home directory pengguna).
Ada login password sederhana. Jalan di port 8080, hanya diakses
dari jaringan lokal (LAN/VPN) — jangan expose langsung ke internet.

Konfigurasi lewat environment:
  FM_ROOT      — folder root yang ditampilkan (default: ~)
  FM_PASSWORD  — password login (WAJIB, tanpa default); server menolak
  start bila kosong atau masih berupa placeholder contoh yang
  dipublikasikan.
  FM_PORT      — port listen (default: 8080)
  FM_COOKIE_SECURE (opsional) — set "1" agar cookie sesi memakai flag
  Secure. Default mati karena server ini HTTP biasa (dipakai lewat
  LAN http://); nyalakan hanya bila akses SELALU lewat HTTPS (mis.
  hanya lewat Cloudflare Tunnel), karena cookie Secure tidak dikirim
  browser lewat koneksi HTTP biasa.
"""
import os
import sys
import hmac
import json
import mimetypes
import secrets
import shutil
import subprocess
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.environ.get("FM_ROOT", os.path.expanduser("~"))
PORT = int(os.environ.get("FM_PORT", "8080"))
PASSWORD = os.environ.get("FM_PASSWORD", "")  # WAJIB diisi lewat env; tanpa default
# Placeholder dari contoh service file dan README yang pernah dipublikasikan —
# server menolak start bila password masih berupa salah satu nilai ini.
PLACEHOLDER_PASSWORDS = {"GANTI_DENGAN_PASSWORD_ANDA", "isi-password-kuat-di-sini"}
# Flag Secure pada cookie sesi (lihat docstring: default mati karena
# server ini HTTP biasa; nyalakan hanya bila akses selalu via HTTPS).
COOKIE_SECURE = os.environ.get("FM_COOKIE_SECURE", "") == "1"
SESSION_TIMEOUT = 86400  # 24 jam
PAGE_LIMIT = 200  # item per halaman saat list folder

SESSIONS = {}  # token -> expiry epoch

# Rate limiting /api/login: maks 5 kali gagal per IP, lalu IP itu
# diblokir 5 menit. Melindungi dari tebakan password berulang.
_LOGIN_FAILS = {}  # ip -> [jumlah_gagal, epoch_akhir_blokir]
_LOGIN_LOCK = threading.Lock()
MAX_LOGIN_FAILS = 5
LOGIN_BLOCK_SECONDS = 300  # 5 menit


def _login_blocked(ip):
    with _LOGIN_LOCK:
        _, until = _LOGIN_FAILS.get(ip, (0, 0))
        return time.time() < until


def _login_failed(ip):
    with _LOGIN_LOCK:
        fails, until = _LOGIN_FAILS.get(ip, (0, 0))
        fails += 1
        if fails >= MAX_LOGIN_FAILS:
            until = time.time() + LOGIN_BLOCK_SECONDS
            fails = 0  # hitungan direset, blokir berjalan
        _LOGIN_FAILS[ip] = (fails, until)


def _login_ok(ip):
    with _LOGIN_LOCK:
        _LOGIN_FAILS.pop(ip, None)


def _cookie_flags():
    # HttpOnly + SameSite=Lax selalu; Secure hanya bila diaktifkan
    # lewat FM_COOKIE_SECURE=1 (akses selalu via HTTPS).
    return "; Secure" if COOKIE_SECURE else ""


def safe_join(rel):
    """Gabung rel path ke ROOT_DIR, tolak kalau keluar dari root."""
    base = os.path.realpath(ROOT_DIR)
    rel = (rel or "").lstrip("/")
    target = os.path.realpath(os.path.join(base, rel))
    if os.path.commonpath([base, target]) != base:
        raise ValueError("path di luar root")
    return target


def rel_of(full):
    base = os.path.realpath(ROOT_DIR)
    return os.path.relpath(full, base)


def count_items(full):
    """Hitung isi folder (cepat, pakai scandir). -1 kalau tidak bisa dibaca."""
    try:
        n = 0
        with os.scandir(full) as it:
            for _ in it:
                n += 1
                if n >= 100000:
                    break
        return n
    except OSError:
        return -1


def fmt_size(n):
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024:
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} PB"


# ---------- status server (CPU/RAM/disk, read-only dari /proc) ----------
_CPU_PREV = None
_CPU_LOCK = threading.Lock()


def _read_cpu_stat():
    """Baca /proc/stat -> {nama_cpu: (total_jiffies, idle_jiffies)}."""
    cpus = {}
    try:
        with open("/proc/stat") as f:
            for line in f:
                if line.startswith("cpu"):
                    parts = line.split()
                    vals = [int(x) for x in parts[1:]]
                    cpus[parts[0]] = (sum(vals), vals[3] + vals[4])  # total, idle+iowait
    except OSError:
        pass
    return cpus


def cpu_percent():
    """% CPU dari delta sejak panggilan sebelumnya. Panggilan pertama -> 0."""
    global _CPU_PREV
    with _CPU_LOCK:
        cur = _read_cpu_stat()
        if not cur or "cpu" not in cur:
            return {"total": 0.0, "cores": []}
        if _CPU_PREV is None:
            _CPU_PREV = cur
            return {"total": 0.0, "cores": []}
        prev = _CPU_PREV
        _CPU_PREV = cur

        def pct(name):
            if name not in prev or name not in cur:
                return 0.0
            dt = cur[name][0] - prev[name][0]
            di = cur[name][1] - prev[name][1]
            return round((1 - di / dt) * 100, 1) if dt > 0 else 0.0

        cores = [pct(k) for k in sorted(x for x in cur if x != "cpu")]
        return {"total": pct("cpu"), "cores": cores}


def entry_info(full, name):
    st = os.stat(full)
    is_dir = os.path.isdir(full)
    info = {
        "name": name,
        "type": "dir" if is_dir else "file",
        "size": 0 if is_dir else st.st_size,
        "size_h": "" if is_dir else fmt_size(st.st_size),
        "mtime": int(st.st_mtime),
    }
    if is_dir:
        c = count_items(full)
        info["items"] = c
        info["items_h"] = "-" if c < 0 else f"{c} item"
    return info


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "DebianFM/1.0"

    # ---------- util ----------
    def log_message(self, *args):
        pass  # diam, biar journal bersih

    def send_json(self, obj, status=200):
        data = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def send_text(self, text, status=200, ctype="text/html; charset=utf-8"):
        data = text.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def authenticated(self):
        cookie = self.headers.get("Cookie", "")
        for part in cookie.split(";"):
            part = part.strip()
            if part.startswith("fm_session="):
                tok = part[len("fm_session="):]
                exp = SESSIONS.get(tok)
                if exp and exp > time.time():
                    return True
                SESSIONS.pop(tok, None)
        return False

    def query(self):
        return urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)

    def read_body(self):
        n = int(self.headers.get("Content-Length") or 0)
        return self.rfile.read(n) if n > 0 else b""

    # ---------- routing ----------
    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        if path == "/api/login":
            return self.send_json({"ok": True})
        if path.startswith("/api/"):
            if not self.authenticated():
                return self.send_json({"ok": False, "error": "belum login"}, 401)
            if path == "/api/list":
                return self.api_list()
            if path == "/api/status":
                return self.api_status()
            if path == "/api/download":
                return self.api_download()
            if path == "/api/preview":
                return self.api_preview()
            if path == "/api/logout":
                return self.api_logout()
            return self.send_json({"ok": False, "error": "endpoint tidak dikenal"}, 404)

        # halaman
        if path in ("/", "/index.html"):
            if not self.authenticated():
                return self.serve_file(os.path.join(BASE_DIR, "login.html"))
            return self.serve_file(os.path.join(BASE_DIR, "app.html"))
        # file statis (icon dll kalau ada)
        if path.startswith("/static/"):
            if not self.authenticated():
                return self.send_json({"ok": False, "error": "belum login"}, 401)
            return self.serve_file(os.path.join(BASE_DIR, path.lstrip("/")))
        return self.send_text("<h1>404</h1>", 404)

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        if path == "/api/login":
            return self.api_login()
        if not self.authenticated():
            return self.send_json({"ok": False, "error": "belum login"}, 401)
        if path == "/api/upload":
            return self.api_upload()
        if path == "/api/mkdir":
            return self.api_mkdir()
        if path == "/api/rename":
            return self.api_rename()
        if path == "/api/delete":
            return self.api_delete()
        if path == "/api/zip":
            return self.api_zip()
        return self.send_json({"ok": False, "error": "endpoint tidak dikenal"}, 404)

    # ---------- halaman ----------
    def serve_file(self, full):
        try:
            with open(full, "rb") as f:
                data = f.read()
        except OSError:
            return self.send_text("<h1>404</h1>", 404)
        ctype = mimetypes.guess_type(full)[0] or "application/octet-stream"
        if full.endswith(".html"):
            ctype = "text/html; charset=utf-8"
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    # ---------- auth ----------
    def api_login(self):
        ip = self.client_address[0]
        if _login_blocked(ip):
            return self.send_json(
                {"ok": False,
                 "error": "terlalu banyak percobaan gagal, coba lagi "
                          "beberapa menit"},
                429)
        try:
            body = json.loads(self.read_body() or b"{}")
        except Exception:
            body = {}
        pw = body.get("password")
        if not isinstance(pw, str):
            pw = ""
        if hmac.compare_digest(pw, PASSWORD):
            _login_ok(ip)
            tok = secrets.token_hex(16)
            SESSIONS[tok] = time.time() + SESSION_TIMEOUT
            data = json.dumps({"ok": True}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Set-Cookie", f"fm_session={tok}; HttpOnly; SameSite=Lax; Path=/; Max-Age={SESSION_TIMEOUT}{_cookie_flags()}")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        else:
            _login_failed(ip)
            self.send_json({"ok": False, "error": "password salah"}, 401)

    def api_logout(self):
        cookie = self.headers.get("Cookie", "")
        for part in cookie.split(";"):
            part = part.strip()
            if part.startswith("fm_session="):
                SESSIONS.pop(part[len("fm_session="):], None)
        data = json.dumps({"ok": True}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Set-Cookie", f"fm_session=; HttpOnly; SameSite=Lax; Path=/; Max-Age=0{_cookie_flags()}")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    # ---------- status server ----------
    def api_status(self):
        cpu = cpu_percent()
        try:
            load1, load5, load15 = os.getloadavg()
        except OSError:
            load1 = load5 = load15 = 0.0
        mem = {"total": 0, "free": 0, "available": 0, "swap_total": 0, "swap_free": 0}
        try:
            with open("/proc/meminfo") as f:
                for line in f:
                    k, _, v = line.partition(":")
                    num = int(v.split()[0]) * 1024  # kB -> byte
                    if k == "MemTotal":
                        mem["total"] = num
                    elif k == "MemFree":
                        mem["free"] = num
                    elif k == "MemAvailable":
                        mem["available"] = num
                    elif k == "SwapTotal":
                        mem["swap_total"] = num
                    elif k == "SwapFree":
                        mem["swap_free"] = num
        except OSError:
            pass
        mem_used = mem["total"] - mem["available"] if mem["total"] else 0
        swap_used = mem["swap_total"] - mem["swap_free"]
        uptime = 0
        try:
            with open("/proc/uptime") as f:
                uptime = int(float(f.read().split()[0]))
        except OSError:
            pass
        disks = []
        seen = set()
        try:
            with open("/proc/mounts") as f:
                mounts = [line.split() for line in f]
        except OSError:
            mounts = []
        for parts in mounts:
            if len(parts) < 3:
                continue
            dev, mp, fstype = parts[0], parts[1], parts[2]
            if not dev.startswith("/dev/"):
                continue
            if fstype not in ("ext4", "ext3", "ext2", "ntfs", "ntfs3", "fuseblk", "vfat", "exfat", "xfs", "btrfs"):
                continue
            mp = urllib.parse.unquote(mp.replace("\\040", " "))
            if mp in seen:
                continue
            seen.add(mp)
            try:
                u = shutil.disk_usage(mp)
            except OSError:
                continue
            disks.append({
                "device": dev, "mount": mp, "fstype": fstype,
                "total": u.total, "used": u.used, "free": u.free,
                "pct": round(u.used / u.total * 100, 1) if u.total else 0,
            })
        disks.sort(key=lambda d: d["mount"])
        top_cpu, top_mem = [], []
        for sort_key, dest in (("-%cpu", top_cpu), ("-%mem", top_mem)):
            try:
                out = subprocess.run(
                    ["ps", "-eo", "pid,comm,%cpu,%mem", "--sort=" + sort_key],
                    capture_output=True, text=True, timeout=5).stdout
                for line in out.strip().split("\n")[1:6]:
                    p = line.split(None, 3)
                    if len(p) == 4:
                        dest.append({"pid": int(p[0]), "name": p[1],
                                     "cpu": float(p[2]), "mem": float(p[3])})
            except Exception:
                pass
        return self.send_json({
            "ok": True,
            "cpu": {"pct": cpu["total"], "cores": cpu["cores"],
                    "count": os.cpu_count() or 1,
                    "load1": round(load1, 2), "load5": round(load5, 2),
                    "load15": round(load15, 2)},
            "mem": {"total": mem["total"], "used": mem_used, "free": mem["free"],
                    "available": mem["available"],
                    "swap_total": mem["swap_total"], "swap_used": swap_used},
            "uptime": uptime,
            "disks": disks,
            "top_cpu": top_cpu,
            "top_mem": top_mem,
        })

    # ---------- API file ----------
    def api_list(self):
        q = self.query()
        rel = (q.get("path", [""])[0] or "")
        try:
            offset = int(q.get("offset", ["0"])[0])
        except ValueError:
            offset = 0
        try:
            limit = int(q.get("limit", [str(PAGE_LIMIT)])[0])
        except ValueError:
            limit = PAGE_LIMIT
        limit = max(1, min(limit, 500))
        try:
            full = safe_join(rel)
        except ValueError:
            return self.send_json({"ok": False, "error": "path tidak valid"}, 400)
        if not os.path.isdir(full):
            return self.send_json({"ok": False, "error": "folder tidak ditemukan"}, 404)
        try:
            with os.scandir(full) as it:
                names = sorted(
                    [e.name for e in it if not e.name.startswith(".")],
                    key=lambda s: s.lower(),
                )
        except OSError as e:
            return self.send_json({"ok": False, "error": str(e)}, 500)
        total = len(names)
        page = names[offset:offset + limit]
        entries = []
        for name in page:
            try:
                entries.append(entry_info(os.path.join(full, name), name))
            except OSError:
                continue
        entries.sort(key=lambda e: (0 if e["type"] == "dir" else 1, e["name"].lower()))
        # breadcrumb: list segmen dari root
        rel_norm = os.path.normpath(rel) if rel else "."
        crumbs = [] if rel_norm in (".", "") else rel_norm.split(os.sep)
        return self.send_json({
            "ok": True, "path": rel_norm if rel_norm != "." else "",
            "crumbs": crumbs, "total": total,
            "offset": offset, "limit": limit,
            "has_more": offset + len(page) < total,
            "entries": entries,
        })

    def api_download(self):
        q = self.query()
        rel = q.get("path", [""])[0]
        try:
            full = safe_join(rel)
        except ValueError:
            return self.send_json({"ok": False, "error": "path tidak valid"}, 400)
        if not os.path.isfile(full):
            return self.send_json({"ok": False, "error": "file tidak ditemukan"}, 404)
        return self.stream_file(full, download=True)

    def api_preview(self):
        q = self.query()
        rel = q.get("path", [""])[0]
        try:
            full = safe_join(rel)
        except ValueError:
            return self.send_json({"ok": False, "error": "path tidak valid"}, 400)
        if not os.path.isfile(full):
            return self.send_json({"ok": False, "error": "file tidak ditemukan"}, 404)
        return self.stream_file(full, download=False)

    def stream_file(self, full, download):
        try:
            size = os.path.getsize(full)
            ctype = mimetypes.guess_type(full)[0] or "application/octet-stream"
            name = os.path.basename(full)
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(size))
            disp = "attachment" if download else "inline"
            self.send_header("Content-Disposition",
                             f'{disp}; filename="{urllib.parse.quote(name)}"')
            self.end_headers()
            with open(full, "rb") as f:
                shutil.copyfileobj(f, self.wfile, length=1024 * 256)
        except (OSError, BrokenPipeError):
            pass

    def api_upload(self):
        q = self.query()
        rel = q.get("path", [""])[0]
        name = q.get("name", [""])[0]
        if not name or "/" in name or name in (".", ".."):
            return self.send_json({"ok": False, "error": "nama file tidak valid"}, 400)
        try:
            folder = safe_join(rel)
        except ValueError:
            return self.send_json({"ok": False, "error": "path tidak valid"}, 400)
        if not os.path.isdir(folder):
            return self.send_json({"ok": False, "error": "folder tidak ditemukan"}, 404)
        data = self.read_body()
        dest = os.path.join(folder, name)
        # jangan timpa diam-diam: tambah (1), (2), ...
        if os.path.exists(dest):
            stem, ext = os.path.splitext(name)
            i = 1
            while os.path.exists(os.path.join(folder, f"{stem} ({i}){ext}")):
                i += 1
            dest = os.path.join(folder, f"{stem} ({i}){ext}")
        try:
            with open(dest, "wb") as f:
                f.write(data)
        except OSError as e:
            return self.send_json({"ok": False, "error": str(e)}, 500)
        return self.send_json({"ok": True, "name": os.path.basename(dest), "size": len(data)})

    def api_mkdir(self):
        try:
            body = json.loads(self.read_body() or b"{}")
        except Exception:
            body = {}
        rel, name = body.get("path", ""), body.get("name", "")
        if not name or "/" in name or name in (".", ".."):
            return self.send_json({"ok": False, "error": "nama folder tidak valid"}, 400)
        try:
            folder = safe_join(rel)
        except ValueError:
            return self.send_json({"ok": False, "error": "path tidak valid"}, 400)
        try:
            os.mkdir(os.path.join(folder, name))
        except FileExistsError:
            return self.send_json({"ok": False, "error": "sudah ada"}, 400)
        except OSError as e:
            return self.send_json({"ok": False, "error": str(e)}, 500)
        return self.send_json({"ok": True})

    def api_rename(self):
        try:
            body = json.loads(self.read_body() or b"{}")
        except Exception:
            body = {}
        rel, new = body.get("path", ""), body.get("new_name", "")
        if not new or "/" in new or new in (".", ".."):
            return self.send_json({"ok": False, "error": "nama baru tidak valid"}, 400)
        try:
            full = safe_join(rel)
        except ValueError:
            return self.send_json({"ok": False, "error": "path tidak valid"}, 400)
        if os.path.realpath(full) == os.path.realpath(ROOT_DIR):
            return self.send_json({"ok": False, "error": "tidak bisa rename folder root"}, 400)
        dest = os.path.join(os.path.dirname(full), new)
        if os.path.exists(dest):
            return self.send_json({"ok": False, "error": "nama sudah dipakai"}, 400)
        try:
            os.rename(full, dest)
        except OSError as e:
            return self.send_json({"ok": False, "error": str(e)}, 500)
        return self.send_json({"ok": True})

    def api_delete(self):
        try:
            body = json.loads(self.read_body() or b"{}")
        except Exception:
            body = {}
        paths = body.get("paths", [])
        if not isinstance(paths, list) or not paths:
            return self.send_json({"ok": False, "error": "tidak ada yang dipilih"}, 400)
        deleted, errors = [], []
        for rel in paths:
            try:
                full = safe_join(rel)
            except ValueError:
                errors.append(rel)
                continue
            if os.path.realpath(full) == os.path.realpath(ROOT_DIR):
                errors.append(rel)
                continue
            try:
                if os.path.isdir(full) and not os.path.islink(full):
                    shutil.rmtree(full)
                else:
                    os.remove(full)
                deleted.append(rel)
            except OSError:
                errors.append(rel)
        return self.send_json({"ok": True, "deleted": deleted, "errors": errors})

    def api_zip(self):
        import zipfile, tempfile
        try:
            body = json.loads(self.read_body() or b"{}")
        except Exception:
            body = {}
        paths = body.get("paths", [])
        if not isinstance(paths, list) or not paths:
            return self.send_json({"ok": False, "error": "tidak ada yang dipilih"}, 400)
        tmp = tempfile.NamedTemporaryFile(suffix=".zip", delete=False)
        try:
            with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
                for rel in paths:
                    try:
                        full = safe_join(rel)
                    except ValueError:
                        continue
                    if os.path.realpath(full) == os.path.realpath(ROOT_DIR):
                        continue
                    if os.path.isdir(full):
                        for dirpath, _, files in os.walk(full):
                            for fn in files:
                                fp = os.path.join(dirpath, fn)
                                z.write(fp, os.path.relpath(fp, os.path.dirname(full)))
                    elif os.path.isfile(full):
                        z.write(full, os.path.basename(full))
            tmp.close()
            return self.stream_file(tmp.name, download=True)
        finally:
            try:
                os.unlink(tmp.name)
            except OSError:
                pass


if __name__ == "__main__":
    if not PASSWORD or PASSWORD in PLACEHOLDER_PASSWORDS:
        print("ERROR: FM_PASSWORD belum diisi dengan password sendiri.",
              file=sys.stderr)
        print("Password kosong atau masih berupa placeholder contoh tidak",
              file=sys.stderr)
        print("diterima (placeholder contoh sudah dipublikasikan).",
              file=sys.stderr)
        print("Jalankan dengan password, contoh:", file=sys.stderr)
        print("  FM_PASSWORD='password-yang-kuat' python3 server.py", file=sys.stderr)
        sys.exit(1)
    print(f"C-Kom File Manager — root: {ROOT_DIR}", flush=True)
    print(f"Jalan di http://0.0.0.0:{PORT}  (buka dari LAN: http://<IP-server>:{PORT})", flush=True)
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
