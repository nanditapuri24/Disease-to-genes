-- Join diseases → proteins → ChEMBL compound properties
-- Run: psql -U postgres -d biochem_hub -f join_by_disease.sql
-- Requires setup_joins.sql to be run first.

-- Disease → Proteins → ChEMBL compounds (via target UniProt accession)
-- ChEMBL: component_sequences.accession = UniProt ID
--         target_components links to assays → activities → molecule_dictionary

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
FROM fdw_diseases.uniprot d
JOIN fdw_proteins.protein_diseases pd ON pd.disease_id = d.entry->>'id'
JOIN fdw_proteins.proteins p ON p.accession = pd.accession
JOIN fdw_chembl.component_sequences cs ON cs.accession = p.accession
JOIN fdw_chembl.target_components tc ON tc.component_id = cs.component_id
JOIN fdw_chembl.assays a ON a.tid = tc.tid
JOIN fdw_chembl.activities act ON act.assay_id = a.assay_id
JOIN fdw_chembl.molecule_dictionary m ON m.molregno = act.molregno
LEFT JOIN fdw_chembl.compound_properties cp ON cp.molregno = m.molregno
ORDER BY d.entry->>'id', p.accession, m.chembl_id
LIMIT 1000;
