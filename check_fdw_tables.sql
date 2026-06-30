-- List all foreign tables in biochem_hub
SELECT table_schema, table_name 
FROM information_schema.tables 
WHERE table_schema IN ('fdw_diseases', 'fdw_proteins', 'fdw_chembl')
ORDER BY table_schema, table_name;
