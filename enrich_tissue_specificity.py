#!/usr/bin/env python3
"""Enrich tissue specificity columns from UniProt XML."""
import csv
import gzip
from pathlib import Path
import xml.etree.ElementTree as ET

NS = {"u": "https://uniprot.org/uniprot"}
BASE = Path(__file__).parent
RESULTS = BASE / "disease_protein_compound_results.csv"
SAMPLE = BASE / "disease_protein_compound_sample.csv"
XML_PATH = BASE / "uniprot_sprot.xml.gz"
TMP_RESULTS = BASE / "disease_protein_compound_results_tissue_enriched.csv"
TMP_SAMPLE = BASE / "disease_protein_compound_sample_tissue_enriched.csv"

XREF_TYPES = {"Bgee", "HPA", "ExpressionAtlas"}


def _collect_text(elem):
    parts = [elem.text or ""]
    for child in elem:
        parts.append(_collect_text(child))
        if child.tail:
            parts.append(child.tail)
    return "".join(parts).strip()


def _norm(s):
    return (s or "").replace("\n", " ").replace(";", ",").strip()


def extract_tissue_details(entry):
    tissues = []
    dev_stages = []
    inductions = []
    xrefs = []

    for comment in entry.findall("u:comment", NS):
        ctype = (comment.get("type") or "").strip().lower()
        text_nodes = comment.findall("u:text", NS)
        texts = [_norm(_collect_text(t)) for t in text_nodes if _norm(_collect_text(t))]
        if not texts:
            continue
        merged = " | ".join(texts)
        if ctype == "tissue specificity":
            tissues.append(merged)
        elif ctype == "developmental stage":
            dev_stages.append(merged)
        elif ctype == "induction":
            inductions.append(merged)

    for dbref in entry.findall("u:dbReference", NS):
        rtype = (dbref.get("type") or "").strip()
        if rtype in XREF_TYPES:
            rid = (dbref.get("id") or "").strip()
            props = []
            for p in dbref.findall("u:property", NS):
                pt = (p.get("type") or "").strip()
                pv = (p.get("value") or "").strip()
                if pt and pv:
                    props.append(f"{pt}={pv}")
            if props:
                xrefs.append(f"{rtype}:{rid} ({'; '.join(props)})")
            else:
                xrefs.append(f"{rtype}:{rid}")

    tissue_specificity = " || ".join(dict.fromkeys(tissues))
    details_parts = []
    if tissues:
        details_parts.append("tissue_specificity=" + " || ".join(dict.fromkeys(tissues)))
    if dev_stages:
        details_parts.append("developmental_stage=" + " || ".join(dict.fromkeys(dev_stages)))
    if inductions:
        details_parts.append("induction=" + " || ".join(dict.fromkeys(inductions)))
    if xrefs:
        details_parts.append("expression_xrefs=" + " || ".join(dict.fromkeys(xrefs)))
    tissue_detailed = " ## ".join(details_parts)
    return tissue_specificity, tissue_detailed, "; ".join(dict.fromkeys(xrefs))


def collect_target_uniprot_ids():
    targets = set()
    with open(RESULTS, "r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            uid = (row.get("uniprot_id") or "").strip()
            if uid:
                targets.add(uid)
    return targets


def build_lookup(target_ids):
    lookup = {}
    with gzip.open(XML_PATH, "rb") as f:
        for _, elem in ET.iterparse(f, events=("end",)):
            if elem.tag != "{https://uniprot.org/uniprot}entry":
                continue
            accessions = [a.text.strip() for a in elem.findall("u:accession", NS) if a.text]
            hit = None
            for acc in accessions:
                if acc in target_ids:
                    hit = acc
                    break
            if hit:
                values = extract_tissue_details(elem)
                for acc in accessions:
                    if acc in target_ids:
                        lookup[acc] = values
            elem.clear()
    return lookup


def enrich_results(lookup):
    with open(RESULTS, "r", encoding="utf-8", newline="") as fin:
        reader = csv.DictReader(fin)
        fieldnames = list(reader.fieldnames or [])
        if "tissue_specificity_detailed" not in fieldnames:
            fieldnames.append("tissue_specificity_detailed")
        if "expression_xrefs" not in fieldnames:
            fieldnames.append("expression_xrefs")
        with open(TMP_RESULTS, "w", encoding="utf-8", newline="") as fout:
            writer = csv.DictWriter(fout, fieldnames=fieldnames, quoting=csv.QUOTE_MINIMAL, extrasaction="ignore")
            writer.writeheader()
            n = 0
            for row in reader:
                uid = (row.get("uniprot_id") or "").strip()
                basic, detailed, xrefs = lookup.get(uid, ("", "", ""))
                if detailed:
                    row["tissue_specificity"] = basic
                    row["tissue_specificity_detailed"] = detailed
                    row["expression_xrefs"] = xrefs
                else:
                    row["tissue_specificity_detailed"] = row.get("tissue_specificity_detailed", "")
                    row["expression_xrefs"] = row.get("expression_xrefs", "")
                writer.writerow(row)
                n += 1
                if n % 500000 == 0:
                    print(f"  Updated {n:,} rows...")

    TMP_RESULTS.replace(RESULTS)


def refresh_sample():
    with open(RESULTS, "r", encoding="utf-8", newline="") as fin:
        reader = csv.DictReader(fin)
        fieldnames = list(reader.fieldnames or [])
        rows = []
        for row in reader:
            if row.get("kegg_pathways", "").strip():
                rows.append(row)
                if len(rows) >= 100:
                    break
    with open(TMP_SAMPLE, "w", encoding="utf-8", newline="") as fout:
        writer = csv.DictWriter(fout, fieldnames=fieldnames, quoting=csv.QUOTE_MINIMAL, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
    TMP_SAMPLE.replace(SAMPLE)


def main():
    if not XML_PATH.exists():
        raise FileNotFoundError(f"Missing XML: {XML_PATH}")
    if not RESULTS.exists():
        raise FileNotFoundError(f"Missing results: {RESULTS}")

    print("Collecting UniProt IDs from results...")
    target_ids = collect_target_uniprot_ids()
    print(f"  Found {len(target_ids):,} unique UniProt IDs")

    print("Extracting detailed tissue/expression annotations from UniProt XML...")
    lookup = build_lookup(target_ids)
    print(f"  Collected annotations for {len(lookup):,} UniProt IDs")

    print("Updating results CSV with detailed tissue columns...")
    enrich_results(lookup)
    print("  Results file updated")

    print("Refreshing sample CSV (100 rows with KEGG pathways)...")
    refresh_sample()
    print("  Sample file updated")

    print("Done.")


if __name__ == "__main__":
    main()
