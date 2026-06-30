#!/usr/bin/env python3
"""
Add FDA approval columns to disease_protein_compound_results.csv.
Uses ChEMBL molecule_dictionary: max_phase=4 means FDA/EMA/WHO approved.

Data source (tried in order):
  1. PostgreSQL 'chembl' database (if loaded via load_chembl.sh)
  2. CSV file: molecule_dictionary CSV in Downloads or Databases folder
  3. Path passed as argument: python3 merge_fda_approval.py /path/to/molecule_dictionary.csv

Run from terminal (not Cursor) to access Downloads:
  cd /Users/Work/Documents/Databases
  python3 merge_fda_approval.py
"""
import csv
import os
import sys
from pathlib import Path

BASE = Path(__file__).parent
RESULTS = BASE / "disease_protein_compound_results.csv"
OUTPUT = BASE / "disease_protein_compound_results_with_fda.csv"
DOWNLOADS = Path.home() / "Downloads"


def _find_psql():
    """Find psql: Postgres.app, EnterpriseDB, or Homebrew."""
    import shutil
    if shutil.which("psql"):
        return "psql"
    # Postgres.app (try version 18 first, then latest)
    for v in ["18", "17", "16", "latest"]:
        p = Path(f"/Applications/Postgres.app/Contents/Versions/{v}/bin/psql")
        if p.exists():
            return str(p)
    # EnterpriseDB installer: /Library/PostgreSQL/16/bin/psql
    for v in ["16", "15", "14", "17"]:
        p = Path(f"/Library/PostgreSQL/{v}/bin/psql")
        if p.exists():
            return str(p)
    # Homebrew
    for base in Path("/opt/homebrew/opt").iterdir() if Path("/opt/homebrew/opt").exists() else []:
        if "postgresql" in str(base.name):
            psql = base / "bin" / "psql"
            if psql.exists():
                return str(psql)
    return None


def load_from_postgres():
    """Load chembl_id, max_phase, first_approval from PostgreSQL chembl database."""
    import subprocess
    psql_cmd = _find_psql() or "psql"
    env = {**os.environ, "PGPASSWORD": os.environ.get("PGPASSWORD", "")}
    if "PGPORT" not in os.environ:
        env["PGPORT"] = "5433"  # Postgres.app default when using non-standard port
    # Postgres.app uses $USER; EnterpriseDB uses postgres
    for db_user in [os.environ.get("USER", "Work"), "postgres"]:
        for dbname in ["chembl", "chembl_36"]:
            try:
                r = subprocess.run(
                    [psql_cmd, "-p", env.get("PGPORT", "5432"), "-U", db_user, "-d", dbname, "-t", "-A", "-F,", "-c",
                    "SELECT chembl_id, max_phase, first_approval FROM molecule_dictionary"],
                    capture_output=True, text=True, timeout=60, env=env
                )
                if r.returncode == 0 and r.stdout.strip():
                    lookup = {}
                    for line in r.stdout.strip().split("\n"):
                        parts = line.split(",", 2)
                        if len(parts) >= 1 and parts[0]:
                            cid = parts[0].strip()
                            max_phase = None
                            if len(parts) >= 2 and parts[1].strip():
                                try:
                                    max_phase = int(float(parts[1]))
                                except (ValueError, TypeError):
                                    pass
                            first_approval = None
                            if len(parts) >= 3 and parts[2].strip():
                                try:
                                    first_approval = int(float(parts[2]))
                                except (ValueError, TypeError):
                                    first_approval = parts[2].strip()
                            lookup[cid] = {
                                "max_phase": max_phase,
                                "first_approval": first_approval,
                                "fda_approved": max_phase == 4 if max_phase is not None else False,
                            }
                    return lookup, None
            except (FileNotFoundError, subprocess.TimeoutExpired, Exception):
                continue

    try:
        import psycopg2
    except ImportError:
        return None, "psycopg2 not installed (pip install psycopg2-binary)"

    last_err = None
    for dbname in ["chembl", "chembl_36"]:
        try:
            conn = psycopg2.connect(
                dbname=dbname,
                user=os.environ.get("PGUSER", os.environ.get("USER", "postgres")),
                password=os.environ.get("PGPASSWORD", ""),
                host=os.environ.get("PGHOST", "localhost"),
                port=os.environ.get("PGPORT", "5433"),
                connect_timeout=5,
            )
            cur = conn.cursor()
            cur.execute("""
                SELECT chembl_id, max_phase, first_approval
                FROM molecule_dictionary
            """)
            rows = cur.fetchall()
            cur.close()
            conn.close()
            lookup = {}
            for chembl_id, max_phase, first_approval in rows:
                lookup[chembl_id] = {
                    "max_phase": max_phase,
                    "first_approval": first_approval,
                    "fda_approved": max_phase == 4 if max_phase is not None else False,
                }
            return lookup, None
        except Exception as e:
            last_err = str(e)
            continue
    return None, f"Could not connect to chembl database: {last_err or 'unknown'}"


def load_from_csv(path):
    """Load from molecule_dictionary CSV. Expects columns: chembl_id, max_phase, first_approval (or similar)."""
    path = Path(path).expanduser()
    if not path.exists():
        return None, f"File not found: {path}"

    lookup = {}
    with open(path, newline="", encoding="utf-8", errors="replace") as f:
        r = csv.DictReader(f)
        cols = [c.lower() for c in (r.fieldnames or [])]
        chembl_col = next((c for c in cols if "chembl" in c and "id" in c), None)
        phase_col = next((c for c in cols if "max_phase" in c or "phase" in c), None)
        approval_col = next((c for c in cols if "first_approval" in c or "approval" in c), None)

        if not chembl_col:
            orig = [c for c in (r.fieldnames or [])]
            return None, f"CSV needs chembl_id column. Found: {orig[:10]}"
        if not phase_col:
            phase_col = None

        for row in r:
            cid = (row.get(chembl_col) or "").strip()
            if not cid:
                continue
            max_phase = None
            if phase_col and row.get(phase_col):
                try:
                    max_phase = int(float(row[phase_col]))
                except (ValueError, TypeError):
                    pass
            first_approval = None
            if approval_col and row.get(approval_col):
                try:
                    first_approval = int(float(row[approval_col]))
                except (ValueError, TypeError):
                    first_approval = row.get(approval_col, "").strip()
            lookup[cid] = {
                "max_phase": max_phase,
                "first_approval": first_approval,
                "fda_approved": max_phase == 4 if max_phase is not None else False,
            }
    return lookup, None


def find_chembl_csv():
    """Search Downloads and Databases for molecule_dictionary or similar ChEMBL CSV."""
    search_dirs = [DOWNLOADS, BASE, Path("/Users/Work/Downloads")]
    patterns = [
        "molecule_dictionary*.csv",
        "molecule_dictionary*.tsv",
        "chembl*molecule*.csv",
        "chembl*molecule*.tsv",
    ]
    for d in search_dirs:
        if not d.exists():
            continue
        try:
            for pat in patterns:
                for f in d.glob(pat):
                    if f.is_file() and f.stat().st_size > 100:
                        return f
        except PermissionError:
            continue
    return None


def main():
    lookup = None
    source = None

    # 1. Try PostgreSQL
    lookup, err = load_from_postgres()
    if lookup:
        source = "PostgreSQL chembl database"
        print(f"Loaded {len(lookup)} compounds from {source}")

    # 2. Try path argument
    if not lookup and len(sys.argv) > 1:
        path = sys.argv[1]
        lookup, err = load_from_csv(path)
        if lookup:
            source = path
            print(f"Loaded {len(lookup)} compounds from {path}")
        else:
            print(f"Could not load from {path}: {err}")

    # 3. Try to find CSV in Downloads or Databases
    if not lookup:
        csv_path = find_chembl_csv()
        if csv_path:
            lookup, err = load_from_csv(csv_path)
            if lookup:
                source = str(csv_path)
                print(f"Loaded {len(lookup)} compounds from {csv_path}")

    if not lookup:
        print("""
Could not find ChEMBL approval data. Options:

1. If ChEMBL is in PostgreSQL, ensure it's running and accessible:
   psql -U postgres -d chembl -c "SELECT count(*) FROM molecule_dictionary;"

2. Export molecule_dictionary from ChEMBL, then run:
   python3 merge_fda_approval.py /path/to/molecule_dictionary.csv

3. Copy molecule_dictionary CSV to Databases folder, then run:
   python3 merge_fda_approval.py
""")
        sys.exit(1)

    # Merge into results CSV
    print(f"Merging FDA approval into {RESULTS}...")
    approved_count = 0
    total = 0

    with open(RESULTS, newline="", encoding="utf-8", errors="replace") as fin:
        reader = csv.DictReader(fin)
        fieldnames = list(reader.fieldnames)
        new_cols = ["fda_approved", "max_phase", "first_approval_year"]
        for c in new_cols:
            if c not in fieldnames:
                fieldnames.append(c)

        with open(OUTPUT, "w", newline="", encoding="utf-8") as fout:
            writer = csv.DictWriter(fout, fieldnames=fieldnames, quoting=csv.QUOTE_MINIMAL, extrasaction="ignore")
            writer.writeheader()
            for row in reader:
                total += 1
                if total % 500000 == 0:
                    print(f"  Processed {total:,} rows...", flush=True)
                cid = (row.get("compound_id") or "").strip()
                info = lookup.get(cid, {})
                row["fda_approved"] = "Yes" if info.get("fda_approved") else "No"
                row["max_phase"] = str(info.get("max_phase") or "")
                row["first_approval_year"] = str(info.get("first_approval") or "")
                if info.get("fda_approved"):
                    approved_count += 1
                writer.writerow(row)

    print(f"Done: {total:,} rows, {approved_count:,} with FDA-approved compounds")
    print(f"Output: {OUTPUT}")

    # Replace original
    OUTPUT.rename(RESULTS)
    print(f"Replaced {RESULTS}")
    print("Columns added: fda_approved, max_phase, first_approval_year")


if __name__ == "__main__":
    main()
