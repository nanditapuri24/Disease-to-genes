-- Quick query on the materialized join (runs instantly)
-- Run: psql -d biochem_hub -f query_joined_data.sql
-- Or: psql -d biochem_hub -c "SELECT * FROM disease_protein_compound LIMIT 10;"

SELECT * FROM disease_protein_compound LIMIT 100;
