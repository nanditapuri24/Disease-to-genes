#!/usr/bin/env python3
"""Merge Gene Ontology and tissue specificity into disease_protein_compound_results.csv."""
import csv
import gzip
import sys
from pathlib import Path
import xml.etree.ElementTree as ET

NS = {"u": "https://uniprot.org/uniprot"}
BASE = Path(__file__).parent
RESULTS = BASE / "disease_protein_compound_results.csv"
SAMPLE = BASE / "disease_protein_compound_sample.csv"
OUT_DIR = Path("/tmp")
XML_PATH = Path("/Users/Work/Downloads/uniprot_sprot.xml.gz")

def text(elem, default=""):
    return (elem.text or "").strip() if elem is not None else default

def _collect_text(elem):
    parts = [elem.text or ""]
    for child in elem:
        parts.append(_collect_text(child))
        if child.tail:
            parts.append(child.tail)
    return "".join(parts).strip()

def extract_go(elem):
    go_terms = []
    for dbref in elem.findall(".//u:dbReference[@type='GO']", NS):
        go_id = dbref.get("id", "")
        if not go_id:
            continue
        term_prop = dbref.find("u:property[@type='term']", NS)
        if term_prop is not None:
            go_terms.append(f"{go_id} ({term_prop.get('value', '')})")
        else:
            go_terms.append(go_id)
    return "; ".join(go_terms)

def extract_tissue(elem):
    for comment in elem.findall(".//u:comment[@type='tissue specificity']", NS):
        text_elem = comment.find("u:text", NS)
        if text_elem is not None:
            return _collect_text(text_elem).replace("\n", " ").replace(";", ",")
    return ""

def main():
    xml_path = Path(sys.argv[1]) if len(sys.argv) > 1 else XML_PATH
    if not xml_path.exists():
        print("Error: XML file not found")
        sys.exit(1)
    if not RESULTS.exists():
        print("Error: disease_protein_compound_results.csv not found")
        sys.exit(1)
    print("Building protein lookup from UniProt XML...")
    lookup = {}
    with gzip.open(xml_path, "rb") as f:
        for event, elem in ET.iterparse(f, events=("end",)):
            if elem.tag != "{https://uniprot.org/uniprot}entry":
                continue
            for acc in elem.findall("u:accession", NS):
                a = text(acc)
                if a:
                    lookup[a] = (extract_go(elem), extract_tissue(elem))
            elem.clear()
    print(f"Loaded {len(lookup)} proteins")
    out_path = OUT_DIR / "disease_protein_compound_results_updated.csv"
    sample_path = OUT_DIR / "disease_protein_compound_sample_updated.csv"
    print("Merging GO and tissue into results...")
    with open(RESULTS, "r", encoding="utf-8", newline="") as fin:
        reader = csv.DictReader(fin, restkey=None)
        fieldnames = [f for f in reader.fieldnames if f is not None] + ["gene_ontology", "tissue_specificity"]
        with open(out_path, "w", encoding="utf-8", newline="") as fout:
            writer = csv.DictWriter(fout, fieldnames=fieldnames, quoting=csv.QUOTE_MINIMAL, extrasaction="ignore")
            writer.writeheader()
            n = 0
            for row in reader:
                go_val, tissue_val = lookup.get(row.get("uniprot_id", ""), ("", ""))
                row["gene_ontology"] = go_val
                row["tissue_specificity"] = tissue_val
                writer.writerow(row)
                n += 1
    print(f"Wrote {n} rows to {out_path}")
    print("Creating sample CSV...")
    with open(out_path, "r", encoding="utf-8", newline="") as fin:
        reader = csv.reader(fin)
        header = next(reader)
        rows = [header]
        for i, row in enumerate(reader):
            if i >= 100:
                break
            rows.append(row)
    with open(sample_path, "w", encoding="utf-8", newline="") as fout:
        csv.writer(fout, quoting=csv.QUOTE_MINIMAL).writerows(rows)
    print(f"Sample saved to {sample_path}")
    print("\nCopy to Databases folder (run with sudo if needed):")
    print(f"  sudo cp {out_path} {RESULTS}")
    print(f"  sudo cp {sample_path} {SAMPLE}")
    print("Done.")

if __name__ == "__main__":
    main()