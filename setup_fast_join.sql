-- Faster approach: copy small tables locally, then materialize the join
-- Run: psql -d biochem_hub -f setup_fast_join.sql
-- Takes a few minutes, then queries are instant

-- Step 1: Copy diseases and proteins into local tables (fast - small datasets)
DROP TABLE IF EXISTS diseases_local CASCADE;
CREATE TABLE diseases_local AS SELECT * FROM fdw_diseases.uniprot;
CREATE INDEX idx_diseases_local_id ON diseases_local ((entry->>'id'));

DROP TABLE IF EXISTS proteins_local CASCADE;
CREATE TABLE proteins_local AS SELECT * FROM fdw_proteins.proteins;
CREATE INDEX idx_proteins_local_accession ON proteins_local (accession);

DROP TABLE IF EXISTS protein_diseases_local CASCADE;
CREATE TABLE protein_diseases_local AS SELECT * FROM fdw_proteins.protein_diseases;
CREATE INDEX idx_pd_local_disease ON protein_diseases_local (disease_id);
CREATE INDEX idx_pd_local_accession ON protein_diseases_local (accession);

-- Step 2: Materialize the full join (one slow run, then instant forever)
DROP TABLE IF EXISTS disease_protein_compound CASCADE;
CREATE TABLE disease_protein_compound AS
SELECT
    d.entry->>'id' AS disease_id,
    d.entry->>'name' AS disease_name,
    p.accession AS uniprot_id,
    p.protein_name,
    p.gene_name,
    m.chembl_id AS compound_id,
    m.pref_name AS compound_name,
    cp.mw_freebase AS molecular_weight,
    cp.alogp,
    cp.hba,
    cp.hbd,
    cp.psa,
    act.standard_value,
    act.standard_units,
    act.standard_type
FROM diseases_local d
JOIN protein_diseases_local pd ON pd.disease_id = d.entry->>'id'
JOIN proteins_local p ON p.accession = pd.accession
JOIN fdw_chembl.component_sequences cs ON cs.accession = p.accession
JOIN fdw_chembl.target_components tc ON tc.component_id = cs.component_id
JOIN fdw_chembl.assays a ON a.tid = tc.tid
JOIN fdw_chembl.activities act ON act.assay_id = a.assay_id
JOIN fdw_chembl.molecule_dictionary m ON m.molregno = act.molregno
LEFT JOIN fdw_chembl.compound_properties cp ON cp.molregno = m.molregno;

-- Add index for fast lookups
CREATE INDEX idx_dpc_disease ON disease_protein_compound (disease_id);
CREATE INDEX idx_dpc_compound ON disease_protein_compound (compound_id);

SELECT count(*) AS "Rows in disease_protein_compound" FROM disease_protein_compound;
