# Database Loading & Joins

Load ChEMBL, UniProt diseases, and UniProt human proteins into PostgreSQL, then join by disease.

## Prerequisites

- PostgreSQL 18 running locally
- `jq` (for diseases JSON)
- Python 3 (for UniProt XML → CSV conversion)

## Load Order

### 1. ChEMBL 36

```bash
chmod +x load_chembl.sh
./load_chembl.sh
```

Or manually:
```bash
tar -xzf ~/Downloads/chembl_36_postgresql.tar.gz -C .
psql -U postgres -c "CREATE DATABASE chembl;"
pg_restore -U postgres -d chembl chembl_36/chembl_36_postgresql/chembl_36_postgresql.dmp
```

### 2. UniProt Diseases

```bash
psql -U postgres -d postgres -f load_diseases.sql
```

### 3. UniProt Human Proteins

UniProt XML must be converted to CSV first (PostgreSQL cannot parse XML directly):

```bash
python3 uniprot_xml_to_csv.py
psql -U postgres -d postgres -f load_uniprot.sql
```

### 4. Cross-Database Joins

Creates `biochem_hub` with postgres_fdw linking all three databases:

```bash
psql -U postgres -d postgres -f setup_joins.sql
```

**Note:** Edit `setup_joins.sql` if your PostgreSQL user is not `postgres` or you use a password.

### 5. Run the Join Query

```bash
psql -U postgres -d biochem_hub -f join_by_disease.sql
```

## Join Path

```
diseases (disease_id, name)
  → protein_diseases (accession, disease_id)
  → proteins (accession, protein_name, gene_name)
  → ChEMBL component_sequences (accession)
  → target_components → assays → activities
  → molecule_dictionary + compound_properties
```

## File Paths

- ChEMBL: `/Users/ahalyaanil/Downloads/chembl_36_postgresql.tar.gz`
- Diseases: `/Users/ahalyaanil/Downloads/diseases_all_2026_03_03.json`
- UniProt XML: `/Users/ahalyaanil/Downloads/uniprot_sprot.xml.gz`
# stealth-start-up-database
