#!/bin/bash
# Pasang reverse proxy Apache: http://c-kom.local/ -> File Manager (port 8080)
# Jalankan dengan: sudo bash ~/filemanager/pasang-c-kom.sh
set -e
# Direktori tempat skrip ini berada (bukan $HOME — di bawah sudo $HOME
# bisa jadi /root, sementara repo diclone di home user biasa).
DIR="$(cd "$(dirname "$0")" && pwd)"
FM_DIR="$DIR"
echo "== 1. Aktifkan modul proxy Apache =="
a2enmod proxy proxy_http
echo "== 2. Pasang config c-kom =="
cp "$FM_DIR/c-kom.conf" /etc/apache2/sites-available/c-kom.conf
echo "== 3. Matikan site default, aktifkan c-kom =="
a2dissite 000-default
a2ensite c-kom
echo "== 4. Tes config Apache =="
apache2ctl configtest
echo "== 5. Reload Apache =="
systemctl reload apache2
echo "== 6. Tes http://c-kom.local/ =="
sleep 1
curl -s -o /dev/null -w "c-kom.local (tanpa port) -> %{http_code}\n" --max-time 8 http://c-kom.local/
echo "SELESAI. Buka http://c-kom.local/ dari HP/laptop."
