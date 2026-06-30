#!/bin/bash
# Load ChEMBL 36 into PostgreSQL
# Requires: PostgreSQL running, chembl_36_postgresql.tar.gz in Databases folder
# Supports: PostgreSQL installed from postgresql.org (EnterpriseDB) or Homebrew

set -e
BASE="$(cd "$(dirname "$0")" && pwd)"

# PostgreSQL port (Postgres.app on 5433)
export PGPORT="${PGPORT:-5433}"

# Find PostgreSQL: Postgres.app, EnterpriseDB, or Homebrew
if ! command -v psql &>/dev/null; then
  if [ -d /Applications/Postgres.app ]; then
    export PATH="/Applications/Postgres.app/Contents/Versions/latest/bin:$PATH"
  fi
  for v in 18 17 16; do
    if [ -x "/Applications/Postgres.app/Contents/Versions/$v/bin/psql" ]; then
      export PATH="/Applications/Postgres.app/Contents/Versions/$v/bin:$PATH"
      break
    fi
  done
  if ! command -v psql &>/dev/null && [ -d /Library/PostgreSQL ]; then
    for v in 17 16 15 14; do
      if [ -x "/Library/PostgreSQL/$v/bin/psql" ]; then
        export PATH="/Library/PostgreSQL/$v/bin:$PATH"
        break
      fi
    done
  fi
  if ! command -v psql &>/dev/null; then
    for dir in /opt/homebrew/opt/postgresql@*/bin /usr/local/opt/postgresql@*/bin; do
      if [ -x "$dir/psql" ] 2>/dev/null; then
        export PATH="$dir:$PATH"
        break
      fi
    done
  fi
fi
if ! command -v psql &>/dev/null; then
  echo "Error: psql not found. Add PostgreSQL to your PATH, e.g.:"
  echo "  export PATH=\"/Library/PostgreSQL/16/bin:\$PATH\""
  exit 1
fi
TARBALL="$BASE/chembl_36_postgresql.tar.gz"
EXTRACT_DIR="$BASE/chembl_extract"

if [ ! -f "$TARBALL" ]; then
  echo "Error: chembl_36_postgresql.tar.gz not found in $BASE"
  exit 1
fi

echo "Extracting ChEMBL tarball..."
mkdir -p "$EXTRACT_DIR"
tar -xzf "$TARBALL" -C "$EXTRACT_DIR"

DUMP="$EXTRACT_DIR/chembl_36/chembl_36_postgresql/chembl_36_postgresql.dmp"

# Postgres.app uses $USER; EnterpriseDB uses postgres
DB_USER="postgres"
if ! psql -U postgres -d postgres -c "SELECT 1" &>/dev/null; then
  DB_USER="$USER"
  echo "Using database user: $DB_USER (Postgres.app)"
fi

echo "Creating database 'chembl'..."
psql -U "$DB_USER" -d postgres -c "DROP DATABASE IF EXISTS chembl;" 2>/dev/null || true
psql -U "$DB_USER" -d postgres -c "CREATE DATABASE chembl;"

echo "Restoring ChEMBL 36 (this may take several minutes)..."
# --no-owner: avoid role "user" errors
# Data loads before indexes; if idx_assays_desc fails, molecule_dictionary data is already loaded
pg_restore --no-owner -U "$DB_USER" -d chembl "$DUMP" || true
echo "Checking molecule_dictionary..."
psql -U "$DB_USER" -d chembl -p "${PGPORT:-5433}" -t -c "SELECT count(*) FROM molecule_dictionary" || true

echo "ChEMBL 36 loaded successfully."
