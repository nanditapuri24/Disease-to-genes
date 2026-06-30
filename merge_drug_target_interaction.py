#!/usr/bin/env python3
"""
Join drug.target.interaction.tsv into disease_protein_compound_results.csv (streaming).

Adds column drug_target_interaction. Match keys (in order, merged uniquely):
  (compound_id, uniprot_id), (compound_id, gene_name),
  (compound_name lower, uniprot_id), (compound_name lower, gene_name)

TSV rows contribute ChEMBL IDs parsed from ACT_SOURCE_URL / MOA_SOURCE_URL.
"""
from __future__ import annotations

import argparse
import csv
import re
import sys
from collections import defaultdict
from pathlib import Path

BASE = Path(__file__).resolve().parent
DEFAULT_RESULTS = BASE / "disease_protein_compound_results.csv"
DEFAULT_SAMPLE = BASE / "disease_protein_compound_sample.csv"
DEFAULT_DTI = BASE / "drug.target.interaction.tsv"

CHEMBL_RE = re.compile(r"CHEMBL\d+", re.I)
MAX_CELL = 12000

# Fields from TSV to pack (short, informative)
PACK_KEYS = (
    "TARGET_NAME",
    "TARGET_CLASS",
    "ACTION_TYPE",
    "ACT_TYPE",
    "ACT_VALUE",
    "ACT_UNIT",
    "RELATION",
    "ACT_SOURCE",
    "TDL",
    "ORGANISM",
    "MOA",
)


def pack_row(rec: dict[str, str]) -> str:
    parts = []
    for k in PACK_KEYS:
        v = (rec.get(k) or "").strip()
        if v:
            parts.append(f"{k}={v}")
    return "|".join(parts)


def load_dti(path: Path) -> tuple[dict, dict, dict, dict]:
    by_chembl_uniprot: dict[tuple[str, str], list[str]] = defaultdict(list)
    by_chembl_gene: dict[tuple[str, str], list[str]] = defaultdict(list)
    by_name_uniprot: dict[tuple[str, str], list[str]] = defaultdict(list)
    by_name_gene: dict[tuple[str, str], list[str]] = defaultdict(list)

    def add(d: dict, key: tuple, val: str) -> None:
        if key[0] is None or key[1] is None:
            return
        lst = d[key]
        if val not in lst:
            lst.append(val)

    with path.open(encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f, delimiter="\t")
        for rec in reader:
            blob = " ".join(
                (rec.get(k) or "")
                for k in ("ACT_SOURCE_URL", "MOA_SOURCE_URL", "ACT_COMMENT")
            )
            chembls = list(dict.fromkeys(m.group(0).upper() for m in CHEMBL_RE.finditer(blob)))
            drug = (rec.get("DRUG_NAME") or "").strip().lower()
            genes = [g.strip().upper() for g in (rec.get("GENE") or "").split("|") if g.strip()]
            accs = [a.strip().upper() for a in (rec.get("ACCESSION") or "").split("|") if a.strip()]
            packed = pack_row(rec)
            if not packed:
                continue

            if chembls:
                for c in chembls:
                    for g in genes:
                        add(by_chembl_gene, (c, g), packed)
                    for a in accs:
                        add(by_chembl_uniprot, (c, a), packed)
            if drug:
                for g in genes:
                    add(by_name_gene, (drug, g), packed)
                for a in accs:
                    add(by_name_uniprot, (drug, a), packed)

    return by_chembl_uniprot, by_chembl_gene, by_name_uniprot, by_name_gene


def lookup(
    row: dict[str, str],
    by_cu: dict,
    by_cg: dict,
    by_nu: dict,
    by_ng: dict,
) -> str:
    cid = (row.get("compound_id") or "").strip().upper()
    uni = (row.get("uniprot_id") or "").strip().upper()
    gene = (row.get("gene_name") or "").strip().upper()
    cname = (row.get("compound_name") or "").strip().lower()

    hits: list[str] = []
    for bucket, key in (
        (by_cu, (cid, uni)),
        (by_cg, (cid, gene)),
        (by_nu, (cname, uni)),
        (by_ng, (cname, gene)),
    ):
        if key in bucket:
            for s in bucket[key]:
                if s not in hits:
                    hits.append(s)
    text = " ;; ".join(hits)
    if len(text) > MAX_CELL:
        text = text[: MAX_CELL - 3] + "..."
    return text


def merge_csv(
    in_path: Path,
    out_path: Path,
    by_cu: dict,
    by_cg: dict,
    by_nu: dict,
    by_ng: dict,
    new_col: str = "drug_target_interaction",
) -> int:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    n = 0
    with in_path.open(encoding="utf-8", newline="") as fin:
        reader = csv.DictReader(fin)
        if not reader.fieldnames:
            raise SystemExit(f"No header in {in_path}")
        fieldnames = list(reader.fieldnames)
        if new_col not in fieldnames:
            fieldnames.append(new_col)
        with out_path.open("w", encoding="utf-8", newline="") as fout:
            writer = csv.DictWriter(fout, fieldnames=fieldnames, extrasaction="ignore")
            writer.writeheader()
            for row in reader:
                row[new_col] = lookup(row, by_cu, by_cg, by_nu, by_ng)
                writer.writerow(row)
                n += 1
                if n % 500_000 == 0:
                    print(f"  ... {n:,} rows", file=sys.stderr)
    return n


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--dti", type=Path, default=DEFAULT_DTI, help="drug.target.interaction.tsv")
    ap.add_argument("--results", type=Path, default=DEFAULT_RESULTS)
    ap.add_argument("--sample", type=Path, default=DEFAULT_SAMPLE)
    ap.add_argument("--results-only", action="store_true")
    ap.add_argument("--sample-only", action="store_true")
    args = ap.parse_args()

    if not args.dti.is_file():
        raise SystemExit(f"Missing DTI file: {args.dti}")

    print("Loading drug–target interaction index...", file=sys.stderr)
    by_cu, by_cg, by_nu, by_ng = load_dti(args.dti)
    print(
        f"  keys: chembl×uniprot={len(by_cu)}, chembl×gene={len(by_cg)}, "
        f"name×uniprot={len(by_nu)}, name×gene={len(by_ng)}",
        file=sys.stderr,
    )

    if not args.results_only:
        if not args.sample.is_file():
            raise SystemExit(f"Missing sample: {args.sample}")
        tmp_s = args.sample.with_suffix(".csv.tmp")
        n = merge_csv(args.sample, tmp_s, by_cu, by_cg, by_nu, by_ng)
        tmp_s.replace(args.sample)
        print(f"Updated {args.sample} ({n:,} rows)", file=sys.stderr)

    if not args.sample_only:
        if not args.results.is_file():
            raise SystemExit(f"Missing results: {args.results}")
        tmp_r = args.results.with_suffix(".csv.tmp")
        print(f"Merging {args.results} -> {tmp_r} ...", file=sys.stderr)
        n = merge_csv(args.results, tmp_r, by_cu, by_cg, by_nu, by_ng)
        print(f"Replacing results ({n:,} rows)...", file=sys.stderr)
        tmp_r.replace(args.results)
        print(f"Updated {args.results}", file=sys.stderr)


if __name__ == "__main__":
    main()
