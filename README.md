# C-Kom File Manager

File manager web ringan untuk server Linux di rumah — buka dan kelola file
server dari HP/laptop lewat browser, tanpa aplikasi tambahan. Python stdlib
saja, tanpa database, tanpa Docker.

**Gratis / open source.** Dibangun untuk server rumah (Debian/Ubuntu/
Raspberry Pi), cocok untuk siapa saja yang ingin mengambil file dari
servernya dengan mudah.

> **English (short):** C-Kom File Manager is a free, lightweight web file
> manager for a home Linux server. Browse, upload, download, preview and
> manage files from your phone or laptop browser. Python stdlib only — no
> database, no Docker. Includes a live server-status dashboard.

## Tampilan

![Halaman login](screenshots/01-login.png)
*Halaman login — satu password untuk masuk.*

![Daftar file, tema terang](screenshots/02-files-light.png)
*Daftar file (tema terang) — folder kuning, file dengan ikon dan ukuran.*

![Daftar file, tema gelap](screenshots/03-files-dark.png)
*Tema gelap — ikut pilihan pengguna, tersimpan di browser.*

![Dashboard status server](screenshots/04-status.png)
*Dashboard "Status server" — CPU, RAM, penyimpanan, uptime, dan proses
teratas, diperbarui otomatis tiap 2 detik.*

![Tampilan grid](screenshots/05-grid.png)
*Tampilan grid — bisa diganti dari tampilan daftar.*

## Fitur

- **Browsing file** — breadcrumb, folder kuning dengan jumlah isi, tombol
  kembali, pagination 200 item/halaman.
- **Upload & download** — upload banyak file sekaligus (nama bentrok
  otomatis jadi `nama (1)`, `nama (2)`...), unduh satu file atau banyak
  file sekaligus sebagai ZIP.
- **Cari & urut** — cari di folder yang sedang dibuka; urut berdasarkan
  nama, ukuran, atau tanggal.
- **Preview langsung** — foto, video, audio, dan teks (txt/md/log/json/
  kode) dibuka di dalam browser tanpa unduh dulu; thumbnail foto kecil
  tampil di daftar.
- **Kelola file** — buat folder, ganti nama, hapus (dengan konfirmasi),
  pilih banyak item dengan checkbox.
- **Tema terang/gelap** — tombol bulan/matahari di bar atas; pilihan
  tersimpan di browser, default mengikuti mode perangkat.
- **Tampilan daftar/grid** — bisa diganti kapan saja, pilihan tersimpan.
- **Dashboard status server** — CPU (total + per-core + load 1/5/15),
  RAM/swap, semua disk, uptime, 5 proses teratas CPU dan RAM; update
  tiap 2 detik saat dibuka.
- **Login password** — sesi cookie 24 jam, HttpOnly.
- **Nama pendek tanpa port (opsional)** — `http://c-kom.local/` lewat mDNS,
  dan tanpa `:8080` lewat reverse proxy Apache.
- **Aman dari path traversal** — semua path dicek dengan `realpath` +
  `commonpath`; symlink yang keluar dari root ditolak.

## Cara pasang

### 1. Salin file ke server

```bash
git clone https://github.com/budiman22/browser-file-manager-nas.git ~/filemanager
cd ~/filemanager
```

Yang dibutuhkan hanya `server.py`, `app.html`, dan `login.html`.
File lainnya opsional (lihat bawah).

### 2. Isi password (WAJIB)

Server **menolak start** bila `FM_PASSWORD` kosong atau masih berupa
placeholder contoh:

```bash
FM_PASSWORD='isi-password-kuat-di-sini' python3 server.py
```

> Ganti `isi-password-kuat-di-sini` dengan password Anda sendiri —
> contoh di atas **bukan** password jadi, jangan dipakai apa adanya.
> Buat password acak yang kuat dengan:
>
> ```bash
> openssl rand -base64 24
> ```
>
> Salin hasilnya (tanpa spasi di awal/akhir) sebagai `FM_PASSWORD`.

Bila jalan, tampil:

```
C-Kom File Manager — root: /home/anda
Jalan di http://0.0.0.0:8080  (buka dari LAN: http://<IP-server>:8080)
```

### 3. Jalankan sebagai service (disarankan)

Edit `filemanager.service` — hapus tanda `#` di baris
`Environment=FM_PASSWORD=...` dan isi password Anda, lalu:

```bash
mkdir -p ~/.config/systemd/user
cp filemanager.service ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now filemanager
systemctl --user status filemanager
```

Cek dari HP/laptop di Wi-Fi yang sama: `http://<IP-server>:8080`,
masukkan password, selesai.

### 4. Opsional — nama pendek `c-kom.local` (mDNS)

Supaya bisa dibuka lewat `http://c-kom.local:8080` tanpa ketik IP:

```bash
sudo apt install python3-venv python3-pip
python3 -m venv ~/mdns-venv
~/mdns-venv/bin/pip install zeroconf
cp mdns-c-kom.service ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now mdns-c-kom
```

Nama dan IP bisa diubah lewat env `MDNS_NAME` / `MDNS_IP`
(di `mdns_publish.py` atau di service). IP LAN terdeteksi otomatis.

### 5. Opsional — tanpa port `:8080` (Apache)

Supaya cukup buka `http://c-kom.local/`:

```bash
sudo bash ~/filemanager/pasang-c-kom.sh
```

Skrip ini mengaktifkan modul proxy Apache, memasang `c-kom.conf`,
dan me-reload Apache. Nama host bisa diganti di `c-kom.conf`.

> **Perhatian:** skrip ini menjalankan `a2dissite 000-default` — site
> default Apache dimatikan, jadi situs lain yang selama ini dilayani
> Apache lewat site default tidak akan kebuka lagi setelah skrip ini
> jalan. Kalau Anda masih butuh site default, jangan jalankan skrip
> ini apa adanya; pasang `c-kom.conf` secara manual dan aktifkan
> dengan `a2ensite c-kom` tanpa mematikan `000-default`.

### mDNS vs Apache — dua hal berbeda, keduanya opsional

- **mDNS (langkah 4)** hanya memberi **nama pendek**: `c-kom.local`
  sebagai pengganti alamat IP. Port tetap ada — alamatnya
  `http://c-kom.local:8080`.
- **Apache (langkah 5)** hanya menghilangkan **port `:8080`** dari
  alamat: `http://c-kom.local/` langsung menuju file manager.
  Apache tidak memberi nama `c-kom.local` itu sendiri — tanpa mDNS,
  alamat tanpa port tetap butuh nama/IP lain yang mengarah ke server
  (misal IP LAN atau entri di `/etc/hosts`).

Keduanya **independen**: boleh pakai salah satu saja, keduanya, atau
tidak sama sekali — file manager tetap jalan di
`http://<IP-server>:8080`. Pasang mDNS dulu kalau mau alamat
`http://c-kom.local:8080`, tambah Apache kalau mau tanpa `:8080`.

### 6. Opsional — tampilkan disk eksternal

Lihat `examples/mount-external-disk.sh` — ubah variabel `LABEL`,
`DEVICE`, dan `MOUNT_DIR` di atas skrip, lalu jalankan dengan sudo.
Disk di-mount **read-only** supaya tidak bisa diubah dari web.

### 7. Opsional — akses dari luar rumah (Cloudflare Tunnel + domain sendiri)

Supaya file manager bisa dibuka dari mana saja lewat alamat tetap
(misal `https://namadomain.my.id`), tanpa port forwarding dan tanpa IP
publik — cocok untuk internet rumah CGNAT. Tunnel-nya gratis, yang
berbayar hanya domainnya (± Rp7.793/tahun untuk `.my.id`).

Tutorial lengkap langkah demi langkah dengan screenshot:
**[docs/tutorial-cloudflare/tutorial-cloudflare-tunnel.md](docs/tutorial-cloudflare/tutorial-cloudflare-tunnel.md)**

## Cara pakai

1. Buka alamat server di browser HP/laptop, masukkan password.
2. Ketuk folder untuk masuk, tombol `‹` untuk kembali, `Home` di
   breadcrumb untuk ke root.
3. Ketuk file untuk preview (foto/video/audio/teks) atau unduh.
4. Centang checkbox untuk memilih banyak item, lalu Unduh (ZIP),
   Ganti nama, atau Hapus.
5. Tombol `+` untuk unggah file atau buat folder baru.
6. Menu `⋮` → **Status server** untuk melihat CPU/RAM/disk/uptime.
7. Tombol bulan/matahari untuk ganti tema; tombol kotak-kotak untuk
   ganti tampilan daftar/grid.

## Konfigurasi

Semua lewat environment variable:

| Variabel | Default | Keterangan |
|---|---|---|
| `FM_PASSWORD` | *(kosong — wajib diisi)* | Password login. Server menolak start bila kosong atau masih berupa placeholder contoh. |
| `FM_ROOT` | `~` (home directory) | Folder root yang ditampilkan. Disk luar bisa ditampilkan dengan mount di dalam folder ini. |

> **Peringatan — `FM_ROOT` default mengekspos seluruh home:**
> dengan default `~`, siapa pun yang tahu password login bisa melihat
> dan mengelola **semua isi home directory**, termasuk folder sensitif
> seperti `.ssh/` (kunci SSH) dan `.config/` (konfigurasi aplikasi).
> Kalau Anda tidak butuh seluruh home, batasi ke folder khusus saja,
> contoh: `FM_ROOT=/home/anda/FileManager` (buat foldernya dulu, lalu
> isi/taruh file yang memang mau dibagikan di sana).
| `FM_PORT` | `8080` | Port listen. |
| `MDNS_NAME` | `c-kom.local` | Nama host mDNS (opsional). |
| `MDNS_IP` | *(deteksi otomatis)* | IP LAN yang dipublish mDNS (opsional). |
| `MDNS_PORT` | `8080` | Port mDNS (opsional). |

Di service systemd, isi lewat baris `Environment=` di
`filemanager.service`.

## Keamanan

- **Password wajib.** Tidak ada password default — server tidak mau
  jalan tanpa `FM_PASSWORD`. Pakai password yang kuat dan berbeda
  dari password lain. Login dibatasi: 5 kali gagal dari satu IP akan
  memblokir IP itu selama 5 menit.
- **Hanya untuk jaringan lokal.** Secara default server mendengarkan
  di `0.0.0.0` (semua interface) tapi dirancang untuk LAN/VPN rumah.
  **Jangan expose langsung ke internet** tanpa proteksi tambahan
  (mis. Tailscale, Cloudflare Tunnel, atau reverse proxy + HTTPS +
  autentikasi).
- **Root dibatasi.** File manager hanya bisa mengakses di bawah
  `FM_ROOT`. Path traversal dan symlink keluar root ditolak.
- **Hapus itu permanen.** Tidak ada tong sampah — file yang dihapus
  lewat web langsung hilang. Hati-hati, dan backup dulu bila ragu.
- **Sesi 24 jam.** Cookie `fm_session` HttpOnly, berlaku 24 jam;
  logout menghapusnya.

## Struktur file

```
server.py                  — server HTTP (Python stdlib saja)
app.html                   — UI utama (daftar file + status server)
login.html                 — halaman login
filemanager.service        — systemd user service
mdns_publish.py            — publish nama mDNS (butuh: pip install zeroconf)
mdns-c-kom.service         — systemd user service untuk mDNS
c-kom.conf                 — VirtualHost Apache (reverse proxy, tanpa :8080)
pasang-c-kom.sh            — installer reverse proxy Apache (sudo)
examples/
  mount-external-disk.sh   — OPSIONAL: mount disk eksternal read-only
screenshots/               — tangkapan layar UI (untuk README ini)
docs/tutorial-cloudflare/ — tutorial Cloudflare Tunnel + domain sendiri (dengan screenshot)
```

## Catatan

- **Gratis / open source.** Silakan dipakai, diubah, dan dibagikan.
  Lisensi: MIT — lihat file `LICENSE`.
- **Belum teruji di HP sungguhan untuk versi publik ini** — versi ini
  digeneralisasi dari instalasi yang sudah berjalan harian di server
  Debian (file manager + mDNS + Apache + status dashboard), dan
  diverifikasi jalan di VM (login, daftar file, status JSON, tema,
  grid). Uji pertama di server Anda: jalankan, login, cek daftar file
  dan Status server.
- Screenshot di atas diambil dari server demo lokal (folder contoh,
  metrik CPU/RAM/disk dari VM demo) — di server Anda isinya akan
  menampilkan file dan metrik server Anda sendiri.
