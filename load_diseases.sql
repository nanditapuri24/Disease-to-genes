-- Load UniProt diseases from JSON into PostgreSQL
-- Run: psql -U postgres -d postgres -f load_diseases.sql
-- Requires: jq installed

\set json_path '/Users/ahalyaanil/Downloads/diseases_all_2026_03_03.json'

-- Create diseases database and schema
DROP DATABASE IF EXISTS diseases;
CREATE DATABASE diseases;

\c diseases

CREATE TABLE diseases (
    disease_id    TEXT PRIMARY KEY,
    name          TEXT NOT NULL,
    acronym       TEXT,
    definition    TEXT,
    alt_names     TEXT[],
    reviewed_cnt  INT DEFAULT 0,
    unreviewed_cnt INT DEFAULT 0,
    raw           JSONB
);

-- Create temp table for raw JSON load
CREATE TABLE diseases_temp (raw JSONB);

-- Load JSON using jq to emit one JSON object per line
COPY diseases_temp (raw) FROM PROGRAM 'jq -c ".results[]" /Users/ahalyaanil/Downloads/diseases_all_2026_03_03.json';

-- Parse and insert
INSERT INTO diseases (disease_id, name, acronym, definition, alt_names, reviewed_cnt, unreviewed_cnt, raw)
SELECT
    raw->>'id',
    raw->>'name',
    raw->>'acronym',
    raw->>'definition',
    COALESCE(
        (SELECT array_agg(x) FROM jsonb_array_elements_text(COALESCE(raw->'alternativeNames', '[]'::jsonb)) x),
        '{}'
    ),
    (raw->'statistics'->>'reviewedProteinCount')::int,
    (raw->'statistics'->>'unreviewedProteinCount')::int,
    raw
FROM diseases_temp;

DROP TABLE diseases_temp;

SELECT count(*) AS "Diseases loaded" FROM diseases;
