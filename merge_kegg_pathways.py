#!/usr/bin/env python3
"""
Merge KEGG pathway data into disease_protein_compound_results.csv using KEGG REST API.
API: https://rest.kegg.jp/  (rate limit: 3 requests/second)
"""
import csv
import re
import ssl
import sys
import time
from pathlib import Path
from urllib.request import urlopen
from urllib.error import HTTPError, URLError

# Avoid SSL cert verification errors on macOS Python
_ssl_ctx = ssl.create_default_context()
try:
    _ssl_ctx.check_hostname = False
    _ssl_ctx.verify_mode = ssl.CERT_NONE
except Exception:
    pass

BASE = Path(__file__).parent

# Valid UniProt IDs: 6-10 alphanumeric chars, optional -digit isoform (e.g. P12345, A1A4Y4, P12345-2)
VALID_UNIPROT = re.compile(r"^[A-Za-z0-9]{6,10}(-[0-9]+)?$")


def is_valid_uniprot(uid: str) -> bool:
    return bool(uid and VALID_UNIPROT.match(uid) and " " not in uid)
RESULTS = BASE / "disease_protein_compound_results.csv"
SAMPLE = BASE / "disease_protein_compound_sample.csv"
OUT_DIR = BASE  # write directly to Databases folder
KEGG_BASE = "https://rest.kegg.jp"
BATCH_SIZE = 10
SLEEP_SEC = 0.35  # ~3 requests/sec


def fetch(url: str, max_retries: int = 3) -> str:
    for attempt in range(max_retries):
        try:
            with urlopen(url, timeout=60, context=_ssl_ctx) as r:
                return r.read().decode("utf-8")
        except (TimeoutError, HTTPError, URLError) as e:
            if attempt < max_retries - 1:
                wait = 5 * (attempt + 1)
                print(f"    Retry in {wait}s...", file=sys.stderr, flush=True)
                time.sleep(wait)
            else:
                raise


def conv_uniprot_to_kegg(uniprot_ids: list[str]) -> dict[str, str]:
    """Convert UniProt IDs to KEGG gene IDs. Returns {uniprot_id: kegg_gene_id}"""
    mapping = {}
    total = (len(uniprot_ids) + BATCH_SIZE - 1) // BATCH_SIZE
    for idx, i in enumerate(range(0, len(uniprot_ids), BATCH_SIZE)):
        if (idx + 1) % 10 == 0 or idx == 0:
            print(f"  Conv {idx + 1}/{total} batches...", file=sys.stderr, flush=True)
        batch = uniprot_ids[i : i + BATCH_SIZE]
        ids_str = "+".join(f"uniprot:{u}" for u in batch)
        url = f"{KEGG_BASE}/conv/genes/{ids_str}"
        try:
            resp = fetch(url)
            for line in resp.strip().split("\n"):
                if not line or line.startswith("#"):
                    continue
                parts = line.split("\t")
                if len(parts) >= 2:
                    # "up:P11473" -> P11473, "hsa:7421" -> hsa:7421
                    up_part = parts[0].strip()
                    kegg_part = parts[1].strip()
                    if up_part.startswith("up:"):
                        up_id = up_part[3:]
                        mapping[up_id] = kegg_part
        except (HTTPError, URLError) as e:
            print(f"  Warning: conv failed for batch: {e}", file=sys.stderr)
        time.sleep(SLEEP_SEC)
    return mapping


def link_pathways(kegg_gene_ids: list[str]) -> dict[str, list[str]]:
    """Get pathway IDs for KEGG gene IDs. Returns {kegg_gene_id: [pathway_ids]}"""
    result = {}
    total = (len(kegg_gene_ids) + BATCH_SIZE - 1) // BATCH_SIZE
    for idx, i in enumerate(range(0, len(kegg_gene_ids), BATCH_SIZE)):
        if (idx + 1) % 10 == 0 or idx == 0:
            print(f"  Link {idx + 1}/{total} batches...", file=sys.stderr, flush=True)
        batch = kegg_gene_ids[i : i + BATCH_SIZE]
        ids_str = "+".join(batch)
        url = f"{KEGG_BASE}/link/pathway/{ids_str}"
        try:
            resp = fetch(url)
            for line in resp.strip().split("\n"):
                if not line or line.startswith("#"):
                    continue
                parts = line.split("\t")
                if len(parts) >= 2:
                    # KEGG returns: gene_id TAB path:pathway_id (e.g. hsa:7421  path:hsa04928)
                    col0, col1 = parts[0].strip(), parts[1].strip()
                    if col0.startswith("path:"):
                        pid, gene_part = col0[5:], col1
                    elif col1.startswith("path:"):
                        pid, gene_part = col1[5:], col0
                    else:
                        continue
                    result.setdefault(gene_part, []).append(pid)
        except (HTTPError, URLError) as e:
            print(f"  Warning: link failed for batch: {e}", file=sys.stderr)
        time.sleep(SLEEP_SEC)
    return result


def main():
    if not RESULTS.exists():
        print("Error: disease_protein_compound_results.csv not found")
        sys.exit(1)

    print("Collecting unique UniProt IDs...")
    uniprot_ids = set()
    with open(RESULTS, "r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            uid = row.get("uniprot_id", "").strip()
            if is_valid_uniprot(uid):
                uniprot_ids.add(uid)
    uniprot_ids = sorted(uniprot_ids)
    print(f"Found {len(uniprot_ids)} unique valid UniProt proteins")

    print("Converting UniProt -> KEGG (rate limited)...")
    up_to_kegg = conv_uniprot_to_kegg(uniprot_ids)
    kegg_ids = list(up_to_kegg.values())
    print(f"Mapped {len(up_to_kegg)} proteins to KEGG")

    print("Fetching KEGG pathways (rate limited)...")
    kegg_to_pathways = link_pathways(kegg_ids)

    # Build uniprot_id -> pathways string
    lookup = {}
    for up_id, kegg_id in up_to_kegg.items():
        pathways = kegg_to_pathways.get(kegg_id, [])
        lookup[up_id] = "; ".join(sorted(set(pathways))) if pathways else ""

    tmp_path = OUT_DIR / "disease_protein_compound_results_NEW.csv"
    sample_path = OUT_DIR / "disease_protein_compound_sample_NEW.csv"

    print("Merging pathways into results...")
    with open(RESULTS, "r", encoding="utf-8", newline="") as fin:
        reader = csv.DictReader(fin, restkey=None)
        fn = [f for f in reader.fieldnames if f is not None]
        if "kegg_pathways" in fn:
            fn = [f for f in fn if f != "kegg_pathways"]
        fieldnames = fn + ["kegg_pathways"]
        with open(tmp_path, "w", encoding="utf-8", newline="") as fout:
            writer = csv.DictWriter(
                fout, fieldnames=fieldnames, quoting=csv.QUOTE_NONNUMERIC, extrasaction="ignore"
            )
            writer.writeheader()
            n = 0
            for row in reader:
                uid = (row.get("uniprot_id") or "").strip()
                pathways = lookup.get(uid, "")
                row["kegg_pathways"] = pathways
                writer.writerow(row)
                n += 1
    print(f"Wrote {n} rows to {tmp_path}")

    # Verify pathways were written
    verify_count = 0
    with open(tmp_path, "r", encoding="utf-8", newline="") as f:
        r2 = csv.DictReader(f)
        for i, row in enumerate(r2):
            if row.get("kegg_pathways", "").strip():
                verify_count += 1
            if i >= 50000:
                break
    print(f"  VERIFY: {verify_count} of first 50k rows have pathways")

    print("Creating sample CSV...")
    with open(tmp_path, "r", encoding="utf-8", newline="") as fin:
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
    # Replace originals
    tmp_path.replace(RESULTS)
    sample_path.replace(SAMPLE)
    print(f"\nReplaced {RESULTS}")
    print(f"Replaced {SAMPLE}")
    print("Done.")


if __name__ == "__main__":
    main()
