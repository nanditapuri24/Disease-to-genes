#!/usr/bin/env python3
"""
Convert UniProt Swiss-Prot XML to CSV for PostgreSQL COPY.
Extracts human proteins (NCBI Taxonomy 9606) with disease annotations.
Output: uniprot_human_proteins.csv, uniprot_protein_diseases.csv
"""
import csv
import gzip
import sys
from pathlib import Path
import xml.etree.ElementTree as ET

NS = {"u": "https://uniprot.org/uniprot"}

def text(elem, default=""):
    return (elem.text or "").strip() if elem is not None else default

def main():
    xml_path = Path("/Users/ahalyaanil/Downloads/uniprot_sprot.xml.gz")
    if len(sys.argv) > 1:
        xml_path = Path(sys.argv[1])
    
    out_dir = Path(__file__).parent
    proteins_csv = out_dir / "uniprot_human_proteins.csv"
    diseases_csv = out_dir / "uniprot_protein_diseases.csv"

    prot_writer = None
    dis_writer = None
    count = 0
    human_count = 0

    for event, elem in ET.iterparse(gzip.open(xml_path, "rb"), events=("end",)):
        if elem.tag != "{https://uniprot.org/uniprot}entry":
            continue

        count += 1
        if count % 10000 == 0:
            print(f"Processed {count} entries, {human_count} human...", file=sys.stderr)

        # Check organism: human = NCBI Taxonomy 9606
        organism = elem.find(".//u:organism/u:dbReference[@type='NCBI Taxonomy']", NS)
        if organism is None or organism.get("id") != "9606":
            elem.clear()
            continue

        human_count += 1

        # Primary accession
        acc_elem = elem.find("u:accession", NS)
        accession = text(acc_elem) if acc_elem is not None else ""

        # Protein name
        rec_name = elem.find(".//u:protein/u:recommendedName/u:fullName", NS)
        protein_name = text(rec_name) if rec_name is not None else ""
        if not protein_name:
            sub = elem.find(".//u:protein/u:submittedName/u:fullName", NS)
            protein_name = text(sub) if sub is not None else ""

        # Gene name
        gene = elem.find(".//u:gene/u:name", NS)
        gene_name = text(gene) if gene is not None else ""

        # Initialize CSV writers
        if prot_writer is None:
            prot_file = open(proteins_csv, "w", newline="", encoding="utf-8")
            prot_writer = csv.writer(prot_file, quoting=csv.QUOTE_MINIMAL)
            prot_writer.writerow(["accession", "protein_name", "gene_name"])
        if dis_writer is None:
            dis_file = open(diseases_csv, "w", newline="", encoding="utf-8")
            dis_writer = csv.writer(dis_file, quoting=csv.QUOTE_MINIMAL)
            dis_writer.writerow(["accession", "disease_id"])

        prot_writer.writerow([accession, protein_name.replace("\n", " "), gene_name])

        # Disease annotations
        for comment in elem.findall(".//u:comment[@type='disease']", NS):
            disease = comment.find("u:disease", NS)
            if disease is not None:
                did = disease.get("id", "")
                if did:
                    dis_writer.writerow([accession, did])

        elem.clear()

    if prot_writer:
        prot_file.close()
    if dis_writer:
        dis_file.close()

    print(f"Done. {human_count} human proteins written.", file=sys.stderr)
    print(f"  {proteins_csv}")
    print(f"  {diseases_csv}", file=sys.stderr)

if __name__ == "__main__":
    main()
