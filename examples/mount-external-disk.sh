#!/bin/bash
# OPSIONAL — Mount disk eksternal read-only supaya tampil di File Manager.
# Hanya jalankan bila Anda mau menampilkan isi disk eksternal lewat web.
# Read-only = aman: tidak bisa ubah/hapus file di disk itu dari web.
# Jalankan dengan: sudo bash mount-external-disk.sh
#
# PRASYARAT: untuk disk NTFS (FSTYPE=ntfs-3g), pasang dulu paketnya:
#   sudo apt install ntfs-3g
# Untuk ext4/vfat (FSTYPE=auto) prasyarat ini tidak perlu.
set -e

# ===== UBAH VARIABEL INI SESUAI DISK ANDA =====
# ⚠️ JANGAN TEBAK DEVICE! Salah ketik DEVICE bisa me-mount (atau
# merusak entri fstab untuk) disk yang salah. Cek dulu dengan langkah
# "0. Cek disk" di bawah (lsblk -f) dan isi DEVICE persis seperti
# yang tampil di sana — bukan dari tebakan atau ingatan.
LABEL="NAMA_LABEL_DISK"        # label filesystem disk (cek dengan: lsblk -f)
DEVICE="/dev/sdX1"             # device disk — ISI DARI HASIL lsblk -f, JANGAN TEBAK!
# Skrip ini dijalankan dengan sudo, jadi $HOME bisa menjadi /root.
# Pakai home milik pengguna asli (bukan /root) supaya folder mount
# berada di dalam FM_ROOT, bukan di /root yang tidak terlihat file manager.
if [ -n "$SUDO_USER" ]; then
  USER_HOME=$(getent passwd "$SUDO_USER" | cut -d: -f6)
  [ -n "$USER_HOME" ] || USER_HOME="$HOME"
else
  USER_HOME="$HOME"
fi
MOUNT_DIR="$USER_HOME/DiskLuar"  # folder tempat disk di-mount (harus di dalam FM_ROOT)
FSTYPE="ntfs-3g"               # ntfs-3g untuk NTFS; "auto" untuk ext4/vfat
OWNER_UID=1000                 # uid pemilik file (cek dengan: id -u)
OWNER_GID=1000                 # gid pemilik file (cek dengan: id -g)
# ===============================================

echo "== 0. Cek disk (JANGAN TEBAK DEVICE) =="
lsblk -f
echo
echo "Pastikan DEVICE di atas skrip ($DEVICE) cocok dengan disk yang"
echo "mau di-mount di daftar lsblk -f di atas: samakan NAME, LABEL,"
echo "dan FSTYPE-nya. Kalau tidak cocok, hentikan (Ctrl+C), betulkan"
echo "variabel DEVICE/LABEL/FSTYPE di atas skrip, lalu jalankan ulang."
if [ "$FSTYPE" = "ntfs-3g" ] && ! command -v mount.ntfs-3g >/dev/null 2>&1; then
  echo "ERROR: FSTYPE=ntfs-3g tapi paket ntfs-3g belum terpasang."
  echo "Pasang dulu: sudo apt install ntfs-3g"
  exit 1
fi
read -r -p "DEVICE=$DEVICE sudah benar? (ketik y untuk lanjut) " JAWAB
case "$JAWAB" in
  y|Y|ya|YA) ;;
  *) echo "Dibatalkan. Betulkan DEVICE di atas skrip lalu jalankan ulang."; exit 1 ;;
esac

echo "== 1. Siapkan folder mount =="
mkdir -p "$MOUNT_DIR"
if mountpoint -q "$MOUNT_DIR"; then
  echo "Sudah ter-mount, lewati mount."
else
  echo "== 2. Mount $DEVICE ($LABEL) read-only =="
  mount -t "$FSTYPE" -o "ro,uid=$OWNER_UID,gid=$OWNER_GID,umask=022" "$DEVICE" "$MOUNT_DIR"
fi
echo "== 3. Verifikasi =="
mount | grep -F "$MOUNT_DIR"
ls "$MOUNT_DIR" | head -20
echo "== 4. Buat permanen (fstab, auto-mount tiap boot) =="
if ! grep -q "$LABEL" /etc/fstab 2>/dev/null; then
  echo "LABEL=$LABEL  $MOUNT_DIR  $FSTYPE  ro,uid=$OWNER_UID,gid=$OWNER_GID,umask=022,nofail  0  0" >> /etc/fstab
  echo "Entri fstab ditambahkan."
else
  echo "Entri fstab sudah ada, lewati."
fi
echo "SELESAI. Buka File Manager lalu masuk folder $(basename "$MOUNT_DIR")."
