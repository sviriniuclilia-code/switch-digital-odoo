#!/usr/bin/env bash
# Backup zilnic Odoo -> Google Drive (criptat), pentru serverul de producție.
# Ce salvează: baza PostgreSQL (pg_dump) + fișierele atașate (filestore).
# Utilizare:  scripts/backup_odoo.sh [nume_baza]      (implicit: switch_prod)
# Necesită:   remote-ul rclone "gdrive-crypt" configurat (vezi docs/backup-google-drive.md)
set -euo pipefail

cd "$(dirname "$0")/.."                      # folderul proiectului (unde e docker-compose.yml)
DB="${1:-switch_prod}"
REMOTE="${BACKUP_REMOTE:-gdrive-crypt:odoo-backup}"
LOCAL_DIR="${BACKUP_DIR:-$HOME/backups/odoo}"
KEEP_LOCAL_DAYS=7
KEEP_DRIVE_DAYS=30
STAMP="$(date +%F_%H%M)"

mkdir -p "$LOCAL_DIR"
echo "[$(date '+%F %T')] Backup $DB începe"

# 1. Baza de date (format comprimat, se restaurează cu pg_restore)
docker compose exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" -Fc "$0"' "$DB" \
  > "$LOCAL_DIR/${DB}_${STAMP}.dump"

# 2. Fișierele atașate (pot lipsi dacă baza nu are încă atașamente)
if docker compose exec -T odoo test -d "/var/lib/odoo/filestore/$DB"; then
  docker compose exec -T odoo tar -czf - -C /var/lib/odoo/filestore "$DB" \
    > "$LOCAL_DIR/${DB}_${STAMP}_filestore.tar.gz"
fi

# 3. Verificare minimă: dump-ul nu e gol
if [ ! -s "$LOCAL_DIR/${DB}_${STAMP}.dump" ]; then
  echo "EROARE: dump gol, nu urc nimic" >&2
  exit 1
fi

# 4. Urcare pe Google Drive (criptat de rclone înainte de trimitere)
rclone copy "$LOCAL_DIR" "$REMOTE" --include "${DB}_${STAMP}*"

# 5. Curățare: 7 zile local, 30 de zile pe Drive
find "$LOCAL_DIR" -type f -name "${DB}_*" -mtime +"$KEEP_LOCAL_DAYS" -delete
rclone delete "$REMOTE" --min-age "${KEEP_DRIVE_DAYS}d" --include "${DB}_*"

echo "[$(date '+%F %T')] Backup $DB gata: $(ls -1 "$LOCAL_DIR" | grep -c "${DB}_${STAMP}") fișiere urcate"
