-- Cross-database join: diseases → proteins → ChEMBL compounds
-- Run after loading chembl, diseases, and proteins databases.
-- Creates a hub database with postgres_fdw linking all three.

-- Run as superuser: psql -U postgres -d postgres -f setup_joins.sql

DROP DATABASE IF EXISTS biochem_hub;
CREATE DATABASE biochem_hub;

\c biochem_hub

CREATE EXTENSION IF NOT EXISTS postgres_fdw;

-- Foreign server for each database (adjust host/port if needed)
CREATE SERVER chembl_fdw FOREIGN DATA WRAPPER postgres_fdw
    OPTIONS (host 'localhost', dbname 'chembl', port '5432');

CREATE SERVER diseases_fdw FOREIGN DATA WRAPPER postgres_fdw
    OPTIONS (host 'localhost', dbname 'diseases', port '5432');

CREATE SERVER proteins_fdw FOREIGN DATA WRAPPER postgres_fdw
    OPTIONS (host 'localhost', dbname 'proteins', port '5432');

-- User mapping: connect to remote DBs as current user (works with Postgres.app)
CREATE USER MAPPING FOR CURRENT_USER SERVER chembl_fdw
    OPTIONS (user 'ahalyaanil');
CREATE USER MAPPING FOR CURRENT_USER SERVER diseases_fdw
    OPTIONS (user 'ahalyaanil');
CREATE USER MAPPING FOR CURRENT_USER SERVER proteins_fdw
    OPTIONS (user 'ahalyaanil');

-- Create schemas first (required on some PostgreSQL versions)
CREATE SCHEMA IF NOT EXISTS fdw_diseases;
CREATE SCHEMA IF NOT EXISTS fdw_proteins;
CREATE SCHEMA IF NOT EXISTS fdw_chembl;

-- Import foreign tables
IMPORT FOREIGN SCHEMA public FROM SERVER diseases_fdw INTO fdw_diseases;
IMPORT FOREIGN SCHEMA public FROM SERVER proteins_fdw INTO fdw_proteins;
-- ChEMBL tables may be in "chembl" or "public" schema (run "\dn" in chembl DB to check)
IMPORT FOREIGN SCHEMA public FROM SERVER chembl_fdw INTO fdw_chembl;
