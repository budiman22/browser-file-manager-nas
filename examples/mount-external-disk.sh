#!/bin/bash
# OPSIONAL — Mount disk eksternal read-only supaya tampil di File Manager.
# Hanya jalankan bila Anda mau menampilkan isi disk eksternal lewat web.
# Read-only = aman: tidak bisa ubah/hapus file di disk itu dari web.
# Jalankan dengan: sudo bash mount-external-disk.sh
set -e

# ===== UBAH VARIABEL INI SESUAI DISK ANDA =====
LABEL="NAMA_LABEL_DISK"        # label filesystem disk (cek dengan: lsblk -f)
DEVICE="/dev/sdX1"             # device disk (cek dengan: lsblk)
MOUNT_DIR="$HOME/DiskLuar"     # folder tempat disk di-mount (harus di dalam FM_ROOT)
FSTYPE="ntfs-3g"               # ntfs-3g untuk NTFS; "auto" untuk ext4/vfat
OWNER_UID=1000                 # uid pemilik file (cek dengan: id -u)
OWNER_GID=1000                 # gid pemilik file (cek dengan: id -g)
# ===============================================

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
