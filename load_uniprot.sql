-- Load UniProt human proteins into PostgreSQL
-- Step 1: Run the Python converter first:
--   python3 uniprot_xml_to_csv.py
-- Step 2: Run this file:
--   psql -U postgres -d postgres -f load_uniprot.sql

DROP DATABASE IF EXISTS proteins;
CREATE DATABASE proteins;

\c proteins

CREATE TABLE proteins (
    accession    TEXT PRIMARY KEY,
    protein_name TEXT,
    gene_name    TEXT
);

CREATE TABLE protein_diseases (
    accession   TEXT REFERENCES proteins(accession),
    disease_id  TEXT,
    PRIMARY KEY (accession, disease_id)
);

\echo 'Loading proteins...'
\copy proteins FROM '/Users/ahalyaanil/Documents/Databases/uniprot_human_proteins.csv' WITH (FORMAT csv, HEADER true)

\echo 'Loading protein-disease links...'
\copy protein_diseases FROM '/Users/ahalyaanil/Documents/Databases/uniprot_protein_diseases.csv' WITH (FORMAT csv, HEADER true)

SELECT count(*) AS "Proteins loaded" FROM proteins;
SELECT count(*) AS "Protein-disease links" FROM protein_diseases;
