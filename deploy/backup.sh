#!/usr/bin/env bash
set -euo pipefail

BACKUP_DIR="${BACKUP_DIR:-/var/backups/alphadesk}"
TIMESTAMP="$(date -u +%Y%m%d_%H%M%S)"
mkdir -p "$BACKUP_DIR"

docker compose exec -T db pg_dump -U "${POSTGRES_USER:-alphadesk}" "${POSTGRES_DB:-alphadesk}" \
  | gzip > "${BACKUP_DIR}/alphadesk_${TIMESTAMP}.sql.gz"

echo "Backup written to ${BACKUP_DIR}/alphadesk_${TIMESTAMP}.sql.gz"
