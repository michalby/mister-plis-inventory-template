# Editing the inventory without breaking the sync with MISTER PLIS

`reagents.xlsx` (the reagents' workbook, as `mister_plis.json` names it; `consumables.xlsx` the same) is edited from two
sides at once:

- **The lab website (MISTER PLIS)** commits every edit made in the lab and pushes it about 20 seconds later. It
  also pulls from GitHub every 15 minutes.
- **People and agents** edit it here, in Excel or with a script.

MISTER PLIS reads the workbook by **sheet name → column name → `label_no`**. When both sides changed the file, it
merges them **cell by cell**: one cell is one reagent (`label_no`) × one column (its name in row 1). Everything below
follows from that. AGENTS.md has the full data rules; this note is the short version, focused on what breaks the sync.

## Before every push

```bash
git pull                                  # right before you start editing
# … edit …
python scripts/export_csv.py              # the CSV is an exact copy of the sheet
python scripts/check_workbook.py          # must print "ok" (it also compares with origin/main: no row deleted…)
git add reagents.xlsx reagents.csv
git commit -m "label_no 14 phenol: storage_exact_location = cabinet C, bottom shelf"
git push                                  # right after, so the lab's next edit starts from yours
```

If the push is rejected, the lab changed something in the meantime:

1. `git pull`.
2. If git reports a conflict on the workbook, take GitHub's version (`git checkout --theirs reagents.xlsx`).
3. Make your change again, run both scripts, and commit.

Never use `--force`, `rebase` of pushed commits or `reset` of `main`. MISTER PLIS merges from the shared history, and
rewriting that history makes its next sync fail.

## What breaks the sync, and what to do instead

| Don't | Why it breaks | Do |
|---|---|---|
| Change, reuse or renumber a `label_no` | It is how rows are matched. A changed number looks like one reagent deleted and a new one added, and the lab's edits to the old number are lost. | Leave numbers alone. A new reagent gets the largest number + 1, in a new row at the bottom. |
| Delete a row | The lab may be editing that reagent. Its number would also be free to reuse by mistake. | `is_disposed` = TRUE and `disposed_date` = today. |
| Rename a column (row 1) | Columns are matched by name. A renamed column is seen as a different column, so the lab's edits to the old one are dropped in the merge, and the filters, the order list and the CSV import stop finding it. | Change what people *see* in sheet `columns` (`label_pl` / `label_en`), never the name in row 1. |
| Remove a column | Same as renaming. | Hide it on the website instead (Settings → Reagents & consumables → the column's *Visible* tick). |
| Add a column only in `reagents` | MISTER PLIS takes types, allowed values and sections from sheet `columns`. | Add it in `reagents` (to the right of its group) **and** a row in `columns` at the same position. |
| Rename or remove a sheet, or rename the file | MISTER PLIS opens `reagents`, `columns` and `storage_categories` by name, in this file name. | Keep them. Extra sheets are fine; they are ignored. |
| Write formulas (`=…`) | The website reads stored values. A formula saved by a script has no stored value, so the cell reads as empty. | Write the value itself. |
| Write TRUE/FALSE or numbers as text | `"TRUE"` (text) is not the boolean TRUE, and `"5"` is not 5. Filters, the order list and the merge compare values exactly. | Real booleans and real numbers. In Python: `True`, `5`, `5.0`. |
| Write dates as Excel dates | The website reads them, but writes dates back as text, and the drop-downs, the CSV and the checker expect text. A column that mixes both is hard to filter and compare. | Text `yyyy-mm-dd`, e.g. `"2026-11-05"`. |
| Use a value outside `values` for an `enum` / `list` column | The website refuses to save the reagent, so nobody can edit it there until it is fixed. | Use the allowed values (those in `values`). Lists use `;` with no spaces. To add a new allowed value, add it to `values` in `columns`. |
| Put "brak danych", "-", "?" or a space in a cell | Filler is read as a real value: it shows up in filters, counts as "filled in", and is a value nobody can tell from data. | Leave the cell truly empty. Empty means unknown. |
| Leave blank rows between reagents, or merge cells | Rows after a blank row can be missed, and merged cells lose their values. | One reagent per row, no gaps. |
| Change many cells "while you're at it" (reformat, re-sort, retype whole columns) | Every cell you touch can clash with a lab edit to the same cell. Then your value wins and the lab's goes into a note, to be sorted out by hand. | Change only the cells you mean to change. Sorting and reformatting don't help the website (it sorts on its own) and only make clashes likelier. |
| Rebuild the workbook from `data/` (`05_build_excel.py`) | It replaces everything edited in the lab. | Edit in place, changing only the cells you mean to. Correct a filled cell only when it is plainly wrong (AGENTS.md); put mere disagreements in `name_check_notes` / `supplier_findings`. |
| Edit `mister_plis.json`, or create or delete files in `info/` | They are written by the website. | In `info/` only change a note's `status` (and `done_by`, `done_at`, and add your messages to `thread`) — see AGENTS.md. |

Formatting is safe: colours, column widths and fonts don't matter to the website. But they carry no meaning either,
so never use a colour where a column belongs.

## Editing with Python (openpyxl)

```python
from openpyxl import load_workbook

wb = load_workbook("reagents.xlsx")   # not read_only, not data_only: keeps the formatting
ws = wb["reagents"]
col = {c.value: c.column for c in ws[1]}                 # column name → column number
row = {ws.cell(r, 1).value: r for r in range(2, ws.max_row + 1) if ws.cell(r, 1).value is not None}  # label_no → row

ws.cell(row[14], col["storage_exact_location"]).value = "cabinet C, bottom shelf"
ws.cell(row[14], col["producer_1_to_order"]).value = True        # a real boolean
ws.cell(row[14], col["order_requested_date"]).value = "2026-11-05"  # a date as text
ws.cell(row[14], col["producer_1_containers_count"]).value = 2   # a real number

wb.save("reagents.xlsx")
```

Then run `export_csv.py` and `check_workbook.py`. Don't use pandas to *write* the workbook: it drops the other
sheets, the drop-down lists and the Excel table. Reading with pandas is fine.

## When the same cell was changed on both sides

If the same cell was changed differently here and in the lab before a sync, MISTER PLIS keeps **GitHub's value** and
goes on syncing. Nothing is lost: it adds a note from the lab (`info/`, user `MISTER PLIS`, about that row) listing each
such cell, the value kept and the value the lab had, e.g.

`- storage_exact_location: kept “cabinet C”; here it was “cabinet B”`

The same happens to a cell changed in the lab in a row deleted here, or in a column removed here (which the table above
says never to do). Whoever deals with the note (the inventory agent, or a person) decides which value is right and
puts it back if needed.

Different cells changed on both sides never clash: they are simply combined.
