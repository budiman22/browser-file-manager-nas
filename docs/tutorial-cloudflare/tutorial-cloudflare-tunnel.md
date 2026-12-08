# Akses File Manager dari Luar Rumah — Cloudflare Tunnel + Domain Sendiri

Tutorial langkah demi langkah: file manager di server rumah (yang normalnya
hanya bisa dibuka lewat Wi-Fi rumah) jadi bisa dibuka dari mana saja lewat
alamat tetap, misal `https://namadomain.my.id` — **tanpa port forwarding,
tanpa IP publik, dan tanpa langganan**. Cocok untuk internet rumah yang
pakai CGNAT (IP publik tidak bisa diakses dari luar).

> **English (short):** Step-by-step tutorial (in Indonesian, with
> screenshots) for exposing this file manager to the internet through a
> free Cloudflare Tunnel with your own domain, so it gets a permanent
> public URL like `https://yourdomain.my.id` — no port forwarding, no
> public IP needed. Works on CGNAT home internet.

## Kenapa cara ini?

- **Internet rumah biasanya CGNAT** — IP publik dari ISP tidak bisa
  dijangkau dari luar, jadi port forwarding tidak jalan.
- **Cloudflare Tunnel gratis** — server membuat koneksi *keluar* ke
  Cloudflare, lalu Cloudflare meneruskan pengunjung ke server. Tidak
  ada port yang dibuka ke internet.
- **Quick tunnel vs named tunnel:**
  - *Quick tunnel* (`*.trycloudflare.com`) — langsung jalan tanpa
    domain, tapi URL-nya **berubah setiap service di-restart**.
  - *Named tunnel* + domain sendiri — URL **tetap selamanya**, misal
    `https://yourdomain.my.id`. Tutorial ini memakai named tunnel.
- **Biaya:** tunnel-nya gratis. Yang berbayar hanya domainnya —
  contoh di tutorial ini domain `.my.id` seharga sekitar **Rp7.793
  per tahun**.

## Yang dibutuhkan

1. File manager sudah jalan di server (lihat [README](../../README.md) —
   minimal sampai langkah 3, service aktif di port 8080).
2. Akun Cloudflare gratis (daftar di
   [dash.cloudflare.com](https://dash.cloudflare.com) pakai email).
3. Satu domain (contoh: `.my.id`, beli di penjual domain mana saja).

## Langkah 1 — Beli domain

Beli domain di penjual pilihanmu, lalu minta penjual mendaftarkan nama
yang kamu mau. Contoh di tutorial ini: `yourdomain.my.id`, dibeli lewat
Shopee sekitar Rp7.793. Setelah aktif, penjual mengirim email
konfirmasi seperti ini:

![Email konfirmasi domain terdaftar](images/01-email-domain-terdaftar.jpg)
*Email dari penjual: domain `yourdomain.my.id` berhasil didaftarkan.*

## Langkah 2 — Verifikasi kepemilikan domain

Di email yang sama ada tautan **"Verify your domain name"** — klik
itu. Verifikasi ini wajib: kalau tidak dilakukan dalam **14 hari**,
domain bisa di-suspend sementara dan baru aktif lagi setelah
verifikasi selesai.

## Langkah 3 — Tambahkan domain ke Cloudflare

1. Buka [dash.cloudflare.com](https://dash.cloudflare.com), login
   pakai email yang sama dengan akun Cloudflare-mu.
2. Ketuk **Add a domain** / **Add site**.

![Tambah domain di Cloudflare](images/02-cloudflare-add-domain.jpg)
*Layar "Add a domain" di dashboard Cloudflare.*

3. Ketik nama domainmu (contoh: `yourdomain.my.id`), lalu **Continue**.
4. Pilih paket **Free** (gratis), lalu **Continue**.
5. Di layar pengaturan AI/bot di bawah ini, tidak usah ubah apa-apa —
   biarkan semua default (Allow), langsung ketuk **Continue** di bawah.

![Pengaturan saat tambah situs](images/03-tambah-situs-pengaturan.jpg)
*Layar Additional configuration — biarkan default, langsung Continue.*

6. Di layar "Review your DNS records" akan tertulis **0 DNS records** —
   itu normal karena domain baru dan belum ada DNS apa-apa. Tidak usah
   tambah record; nanti DNS-nya dibuat otomatis oleh tunnel. Ketuk
   **Continue**.

![Review DNS records: 0 record](images/04-review-dns-records.jpg)
*0 DNS records itu normal untuk domain baru — lanjut saja.*

## Langkah 4 — Ubah nameserver domain ke Cloudflare

Setelah Continue, Cloudflare menampilkan **2 nameserver** milikmu
(namanya beda tiap akun). Contoh di tutorial ini:

- `adam.ns.cloudflare.com`
- `lily.ns.cloudflare.com`

![Nameserver Cloudflare](images/05-nameserver-cloudflare.jpg)
*Dua nameserver Cloudflare untuk domain ini — catat keduanya.*

Nameserver lama (dari penjual) harus diganti dengan dua nameserver
ini. Kirim pesan ini ke penjual domainmu:

> Halo, tolong ubah nameserver domain `yourdomain.my.id` ke nameserver
> Cloudflare berikut: `adam.ns.cloudflare.com` dan
> `lily.ns.cloudflare.com`. Terima kasih.

![Chat dengan penjual domain](images/06-chat-penjual-ubah-nameserver.jpg)
*Pesan ke penjual dan balasannya — nameserver diubah sekitar 2 menit
kemudian.*

> **Jangan klik tombol "I updated my nameservers" dulu** — baru klik
> setelah penjual membalas dan mengubah nameservernya.

## Langkah 5 — Tunggu zone jadi Active

Setelah penjual mengubah nameserver, balik ke halaman Cloudflare tadi
dan ketuk tombol biru **"I updated my nameservers"**. Cloudflare lalu
memeriksa nameservernya — tertulis prosesnya 1–2 jam, tapi kalau DNS
sudah tersebar biasanya jauh lebih cepat.

![Menunggu nameserver](images/07-menunggu-nameserver.jpg)
*Layar "Waiting for your registrar" — ketuk "Check nameservers now"
supaya Cloudflare periksa langsung.*

Kalau sudah beres, Cloudflare mengirim email konfirmasi seperti ini:

![Email domain Active](images/08-email-domain-active.jpg)
*Email dari Cloudflare: "Our network is now boosting yourdomain.my.id's
speed and security" — zone sudah Active.*

Cek cepat dari terminal (opsional): nameserver domain sudah menjawab
nameserver Cloudflare:

```bash
dig NS yourdomain.my.id +short
# adam.ns.cloudflare.com.
# lily.ns.cloudflare.com.
```

## Langkah 6 — Pasang cloudflared di server

Unduh binary `cloudflared` (gratis, tanpa `apt`/sudo) dan cek versinya:

```bash
mkdir -p ~/cloudflared && cd ~/cloudflared
curl -L -o cloudflared \
  https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64
chmod +x cloudflared
./cloudflared --version
```

### Verifikasi checksum (jangan dilewati)

File yang diunduh adalah program yang akan jalan di servermu —
pastikan isinya sama persis dengan yang dirilis Cloudflare, bukan
file yang diubah di tengah jalan:

```bash
sha256sum cloudflared
```

Buka halaman rilis Cloudflare di
[github.com/cloudflare/cloudflared/releases/latest](https://github.com/cloudflare/cloudflared/releases/latest),
cari bagian **"SHA256 Checksums"**, lalu bandingkan angka di samping
`cloudflared-linux-amd64` dengan hasil `sha256sum` di atas. **Kedua
angka harus sama persis.** Kalau beda — atau kalau tidak ada entri
`cloudflared-linux-amd64` di halaman rilis itu — **jangan jalankan
binary-nya**: hapus (`rm cloudflared`) dan unduh ulang dari halaman
rilis resmi yang sama.

> **Batasan yang perlu diketahui:** Cloudflare **tidak** menyediakan
> file checksum terpisah (tidak ada `cloudflared-linux-amd64.sha256`
> yang bisa diunduh — URL itu 404); checksum hanya tercantum di badan
> halaman rilis, dan nilainya **berubah di setiap versi**. Jadi tidak
> ada perintah verifikasi otomatis yang sekali tulis berlaku selamanya
> — perbandingan di atas harus dilakukan manual tiap kali mengunduh,
> dan **jangan pernah menyalin nilai hash dari tutorial, chat, atau
> situs lain**. Risiko bila dilewati: binary yang corrupt atau
> disusupi tetap jalan di server tanpa ada yang tahu.

## Langkah 7 — Login dan otorisasi tunnel

Jalankan login di server — perintah ini menampilkan sebuah tautan:

```bash
./cloudflared tunnel login
```

Buka tautan itu di HP/laptop, login Cloudflare, lalu **pilih zone
(domain) yang mau dipakai tunnel** dan ketuk Authorize/Allow:

![Otorisasi tunnel, pilih zone](images/09-otorisasi-tunnel-pilih-zone.jpg)
*Halaman "Authorize Cloudflare Tunnel" — ketuk baris domainmu, lalu
Authorize.*

Login berhasil kalau file `~/.cloudflared/cert.pem` tersimpan.

> **Catatan:** kalau di halaman otorisasi tidak ada zone yang bisa
> dipilih, berarti domainmu belum ditambahkan ke Cloudflare atau
> zonenya belum Active — kembali ke Langkah 3–5 dulu.

## Langkah 8 — Buat named tunnel dan arahkan domain

Masih di server, buat tunnel bernama (contoh: `mytunnel`), buat DNS-nya,
dan isi config:

```bash
./cloudflared tunnel create mytunnel
./cloudflared tunnel route dns mytunnel yourdomain.my.id
```

Isi `~/.cloudflared/config.yml`:

```yaml
tunnel: mytunnel
credentials-file: /home/<user>/.cloudflared/<id-tunnel>.json

ingress:
  - hostname: yourdomain.my.id
    service: http://localhost:8080
  - service: http_status:404
```

(Ganti `<user>` dengan user servermu dan `<id-tunnel>` dengan ID yang
dicetak perintah `tunnel create`. Port `8080` adalah port file
manager — sesuaikan kalau kamu pakai port lain.)

## Langkah 9 — Jalankan tunnel sebagai service

Buat service user systemd `~/.config/systemd/user/cloudflared.service`:

```ini
[Unit]
Description=Cloudflare Tunnel (named) untuk File Manager
After=network-online.target

[Service]
ExecStart=/home/<user>/cloudflared/cloudflared tunnel run mytunnel
Restart=on-failure
RestartSec=10

[Install]
WantedBy=default.target
```

Lalu aktifkan:

```bash
systemctl --user daemon-reload
systemctl --user enable --now cloudflared
systemctl --user status cloudflared
```

Cek dari mana saja (HP pakai data seluler, bukan Wi-Fi rumah):

```bash
curl -s -o /dev/null -w "%{http_code}\n" https://yourdomain.my.id/
# 200 — halaman login file manager
```

Buka `https://yourdomain.my.id` di browser HP — harusnya langsung muncul
halaman login file manager. **URL ini tetap**, tidak berubah walau
service/server di-restart.

> Kalau sebelumnya kamu memakai quick tunnel
> (`*.trycloudflare.com`), URL lama itu **sudah tidak berlaku** begitu
> service diganti ke named tunnel — ganti dengan domain tetap di semua
> tempat yang memakainya (misal kolom URL cadangan di aplikasi
> [C-Kom Monitor](https://github.com/budiman22/ckom-monitor)).

## Alternatif cepat tanpa domain — quick tunnel

Kalau hanya mau coba-coba dulu tanpa beli domain, quick tunnel cukup:

```bash
./cloudflared tunnel --url http://localhost:8080
```

Cloudflare memberi URL `https://<acak>.trycloudflare.com` yang langsung
bisa dibuka. Kekurangannya: URL berubah setiap service di-restart,
jadi tidak cocok untuk pemakaian permanen.

## Kalau ada masalah

| Gejala | Kemungkinan penyebab |
|---|---|
| Halaman otorisasi tidak ada zone untuk dipilih | Domain belum ditambah ke Cloudflare / zone belum Active (Langkah 3–5) |
| `cloudflared tunnel login` gagal ("Failed to fetch resource") | Sama seperti di atas — belum ada zone yang bisa dipilih |
| Zone tidak kunjung Active | Penjual belum mengubah nameserver, atau klik "Check nameservers now" di dashboard; cek `dig NS <domain> +short` |
| `https://domain` tidak bisa dibuka | Service `cloudflared` tidak jalan (`systemctl --user status cloudflared`), atau `config.yml` salah (hostname/port) |
| File manager kebuka tapi login gagal | Itu urusan password file manager (`FM_PASSWORD`), bukan tunnel — cek service `filemanager` |
| URL lama `*.trycloudflare.com` mati | Wajar — quick tunnel mati begitu service diganti ke named tunnel; pakai domain tetap |

## Ringkasan biaya

| Item | Biaya |
|---|---|
| Cloudflare Tunnel | Gratis |
| Akun Cloudflare (paket Free) | Gratis |
| Domain `.my.id` (contoh) | ± Rp7.793 / tahun |
| **Total** | **± Rp7.793 / tahun** |
