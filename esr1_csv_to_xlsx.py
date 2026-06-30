#!/usr/bin/env python3
"""Write esr1_gene_ci3c01619_sources.xlsx from the CSV; does not modify the CSV."""
import csv
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent
VENDOR = BASE / ".vendor_openpyxl"
if VENDOR.is_dir():
    sys.path.insert(0, str(VENDOR))

try:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment
except ImportError as e:
    raise SystemExit(
        "openpyxl required: pip install openpyxl\n"
        f"Or: python3 -m pip install openpyxl -t {VENDOR}"
    ) from e

CSV_PATH = BASE / "esr1_gene_ci3c01619_sources.csv"
XLSX_PATH = BASE / "esr1_gene_ci3c01619_sources.xlsx"


def main() -> None:
    if not CSV_PATH.is_file():
        raise SystemExit(f"Missing {CSV_PATH}")

    wb = Workbook()
    ws = wb.active
    ws.title = "ESR1"

    wrap = Alignment(wrap_text=True, vertical="top")

    with CSV_PATH.open(encoding="utf-8", newline="") as f:
        reader = csv.reader(f)
        for row_i, row in enumerate(reader):
            for col_i, val in enumerate(row, start=1):
                cell = ws.cell(row=row_i + 1, column=col_i, value=val)
                if col_i in (3, 4):  # value, source_url — often long
                    cell.alignment = wrap

    ws.column_dimensions["A"].width = 14
    ws.column_dimensions["B"].width = 28
    ws.column_dimensions["C"].width = 80
    ws.column_dimensions["D"].width = 56
    ws.freeze_panes = "A2"

    wb.save(XLSX_PATH)
    print(f"Wrote {XLSX_PATH} ({CSV_PATH.name} unchanged)")


if __name__ == "__main__":
    main()
