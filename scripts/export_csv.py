"""Write the CSV copies of the two workbooks: the reagents' (file names from mister_plis.json, by default
reagents.xlsx → reagents.csv) and the consumables' (mister_plis_consumables.json, by default consumables.xlsx →
consumables.csv).

Run it after every change to a workbook, in the same commit:
    python scripts/export_csv.py

Each CSV is an exact copy of its sheet: UTF-8, comma-separated, the header row, then one row per item in the
workbook's order. Empty cell → empty field; TRUE/FALSE for booleans; whole numbers without ".0"; dates
yyyy-mm-dd. MISTER PLIS writes the CSV the same way, so the file only changes where a value changed.
"""
import csv
import datetime as dt
import json
from pathlib import Path

from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parent.parent


def _book(config: str, workbook: str, sheet: str, out: str, key: str) -> tuple:
    """(workbook, sheet, CSV, key column) as MISTER PLIS reads them: its settings file, else its defaults."""
    try:
        c = json.loads((ROOT / config).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        c = {}
    c = c if isinstance(c, dict) else {}

    def name(k, default):
        v = str(c.get(k) or default)
        return default if "/" in v or "\\" in v or v.startswith(".") else v
    return (ROOT / name("workbook", workbook), str(c.get("sheet") or sheet), ROOT / name("csv", out), str(c.get("key") or key))


# (workbook, sheet, CSV, key column): the reagents, and the consumables
BOOKS = [_book("mister_plis.json", "reagents.xlsx", "reagents", "reagents.csv", "label_no"),
         _book("mister_plis_consumables.json", "consumables.xlsx", "consumables", "consumables.csv", "item_no")]


def csv_val(v):
    if v is None:
        return ""
    if isinstance(v, bool):
        return "TRUE" if v else "FALSE"
    if isinstance(v, float) and v.is_integer():
        return str(int(v))  # Excel keeps 100.0 as 100; write it the same way whatever reads it
    if isinstance(v, (dt.datetime, dt.date)):
        return v.strftime("%Y-%m-%d")
    return v


def export(xlsx: Path, out: Path, sheet: str) -> int:
    ws = load_workbook(xlsx, read_only=True, data_only=True)[sheet]
    rows = ws.iter_rows(values_only=True)
    header = [h for h in next(rows) if h is not None]
    n = 0
    with open(out, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(header)
        for r in rows:
            r = list(r)[:len(header)]
            if r[0] is None:  # past the last row
                continue
            w.writerow([csv_val(v) for v in r])
            n += 1
    return n


if __name__ == "__main__":
    for xlsx, sheet, out, _key in BOOKS:
        if xlsx.exists():
            print(f"{export(xlsx, out, sheet)} rows of {sheet} → {out.name}")
