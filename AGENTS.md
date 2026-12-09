# Notes for agents

These notes are for a lab's inventory made from the MISTER PLIS inventory template. (In
`michalby/mister-plis-inventory-template` itself, CLAUDE.md's rules apply.)

## Version control
- This folder is a **git repository** (branch `main`).
- **Always commit your changes** after each meaningful step (an edited workbook, a script change, etc.). Use clear
  commit messages.
- Do not rewrite history or force-push.

**Before editing a workbook, read [EDITING.md](EDITING.md)** — what keeps the sync with the lab website working,
and `scripts/check_workbook.py`, which must print "ok" before every push.

## Remote
- The lab's repository on GitHub (remote `origin`, branch `main`). Push after committing.
- **Others write here too.** MISTER PLIS (the lab website) commits every edit made in the lab, under the name of
  the person who made it (email `reagents@mister-plis.local`). People and other agents commit here as well. See
  "Working with git" below.

## Python
- When `mister-plis` is cloned next to this repository, use its environment: `../mister-plis/.venv/bin/python`. If
  that `.venv` doesn't exist yet, make it with `./scripts/setup.sh --dev` in `../mister-plis`.
- Without a MISTER PLIS checkout (e.g. the inventory agent, which has only this repository), make an environment
  **outside** this folder and install only openpyxl: `python3 -m venv ../inventory-venv && ../inventory-venv/bin/pip
  install openpyxl`. Don't create a `.venv` inside this repository, and don't use a shared or global environment.

## The inventory agent
An agent may run every day on this repository and the web, following [INVENTORY_AGENT.md](INVENTORY_AGENT.md): it
works through the notes from the lab, fills in and checks the reagents' data from public sources, corrects plainly
wrong values and merges duplicate entries. It writes what it did in the `agent_log` column of each row it changed,
and a report of each run in `agent-reports/`.

## Project layout
- `reagents.xlsx` – **the reagents: the master copy** (the file name is the one `mister_plis.json` gives). People
  edit it through MISTER PLIS (and in Excel); MISTER PLIS reads it from here and writes the edits back. MISTER PLIS
  makes it, empty, when the lab presses **Start an empty inventory**.
- `reagents.csv` – an exact copy of the `reagents` sheet. Regenerate it with `scripts/export_csv.py` in the same
  commit as every change to the workbook; it is what lets git show the changes.
- `consumables.xlsx` / `consumables.csv` – the consumables (sheet `consumables`, key `item_no`, its own `columns`
  sheet), the same rules as the reagents.
- `mister_plis.json` – how MISTER PLIS shows the reagents (the workbook's name, the title column, quick filters, list
  columns); `mister_plis_consumables.json` the same for the consumables, once someone changes how they are shown.
  Both are written by MISTER PLIS.
- `info/` – notes from the lab, written by MISTER PLIS (see "Notes from the lab" below); `info/files/<note id>/` –
  the files attached to them.
- `INVENTORY_AGENT.md` – the instructions of the daily inventory agent; `agent-reports/` – its reports.
- `scripts/` – `export_csv.py` (both CSVs) and `check_workbook.py` (both workbooks, and what changed since GitHub's
  version).

## The workbook is the master copy
- To add information (a PubChem lookup, supplier data…), **edit the workbook in place**, changing only the cells you
  mean to change. Never rebuild it from scratch.
- **A filled cell may be corrected when it is plainly wrong** (a misspelt name, a container size that can't be right,
  a molar mass of a different compound…) or when a note from the lab asks for it. Say in the commit message, and in
  `agent_log` if you are the inventory agent, what the old value was and why it was wrong. When it is only a
  disagreement between sources, not a plain error, keep the value and note the disagreement in `name_check_notes`
  or `supplier_findings`.
- Keep the file names and the sheet names (`reagents`, `columns`, and `storage_categories` if the lab added one).
- After any change, run `scripts/export_csv.py` and `scripts/check_workbook.py`, then commit the workbook and the CSV together.

## Sheet `reagents`
- **Layout:** one header row with snake_case ASCII column names, then one reagent per row. No blank rows, no
  merged cells, no formulas. Formatting carries no meaning: anything that matters gets its own column.
- **Key: `label_no`.** It is the number on the container label: unique, never changed and never reused. A new
  reagent gets the largest `label_no` + 1 and goes at the bottom (extend the Excel table to cover it).
- **Rows are never deleted.** A reagent that is used up or thrown away gets `is_disposed` = TRUE and a `disposed_date`.
- **Values:**
  - An empty cell means unknown. Never write filler such as "n/a", "-" or "?".
  - Booleans are real TRUE/FALSE, and numbers are real numbers.
  - **Dates are text in the form `yyyy-mm-dd`.**
  - Lists are separated by `;` with no spaces (`B;C`, `H225;H319`).
- **Consistent spelling in the columns people filter by:** `producer_N_name` uses the names already in use;
  `storage_category_primary` and `storage_categories` use the lab's own codes (those of a `storage_categories`
  sheet, if there is one); an `enum` or `list` column takes only the values in its row of sheet `columns`.
- **Producers:** up to 5 per reagent, in `producer_N_*` columns (name, supplier, catalog_no, lot_no, production_date,
  expiry_date, opened_date, product_url, container_size, container_unit, containers_count, price, notes, to_order,
  order_amount, ordered). Fill the slots from 1 upwards. One slot is one producer's lot, so the dates belong to that
  slot.
- **Bottle dates** (per slot, text `yyyy-mm-dd`, copied from the label): `producer_N_production_date`,
  `producer_N_expiry_date` (use by), `producer_N_opened_date` (first opened). An empty `opened_date` means **not
  opened**, and MISTER PLIS shows it that way, so only fill it when the container really has been opened.
- **Identity:** `name_en`, `name_pubchem`, `name_iupac`, `cas_no`, `formula`, `molar_mass_g_mol`, `pubchem_cid`,
  `is_polymer_or_mixture` (TRUE for polymers, mixtures, media, enzymes, kits: no single molar mass).
- **Purity:** `purity_percent` (a number, %, as on the label: `99.8`, `96`, `37` for concentrated HCl; empty =
  unknown, never a guess). MISTER PLIS fills it, with `molar_mass_g_mol`, into its solution calculator ("Make a
  solution" on a reagent's page).
- **Storage:** `storage_category_primary` (and all of them in `storage_categories`), `storage_exact_location` (the
  precise spot), and the supplier's conditions: `supplier_storage_temp`, `supplier_storage_source`,
  `supplier_product_url`.
- **GHS pictograms:** `ghs01_explosive` … `ghs09_environmental` (booleans; a workbook started by an older MISTER PLIS
  names the last one `ghs09_environment`: keep whatever the workbook has). `ghs_hazard_statements` (`H225;H319`),
  `ghs_source` (where they come from), `ghs_verified` = TRUE once they have been checked against the label.
- **Borrowing:** `is_borrowed`, `borrowed_from`, `borrowed_by`, `borrowed_date`.
- **`agent_log`** (the last column): what the inventory agent changed in this row and why, newest line first, each
  entry tagged `[note <id>]` (asked for in a note from the lab), `[fix]` (a plainly wrong value corrected, with the
  old value) or `[public <source>]` (filled or checked from public data). People may write in it too.
- **Ordering**, per producer slot, in three stages:
  1. Needs ordering: `producer_N_to_order` = TRUE, with `producer_N_order_amount` (e.g. `2 × 1 L`).
  2. Ordered: `producer_N_ordered` = TRUE.
  3. Delivered: both FALSE, `order_amount` emptied and `containers_count` updated. A new lot also gets its own
     `lot_no`, `production_date` and `expiry_date`, and an empty `opened_date`.

  Notes about the whole reagent go in `order_note`, `order_requested_by` and `order_requested_date`.

A workbook started by an older MISTER PLIS may lack some of these columns. Don't add them by hand unless the lab asks;
say which are missing (the inventory agent: in its report).

## Sheet `columns` — the field list MISTER PLIS uses
It has one row per column of `reagents`, in the same order, with these headings:
`column | type | values | label_pl | label_en | group | description_pl`.
- `type` is one of `text`, `integer`, `number`, `boolean`, `date`, `enum`, `list`.
- `values` holds the allowed values of an `enum` or `list` column, separated by `;`.
- `label_pl` and `label_en` are the short names shown on screen.
- `group` is the section of the edit view: `identification`, `status`, `storage`, `borrowing`, `hazards`,
  `producers`, `ordering` or `notes`.
- **Adding a column:** add it to `reagents` (to the right of its group, or at the end) **and** give it a row here.
- Don't rename or remove columns: MISTER PLIS and the CSV import depend on them. If one really must change, say so
  in the commit message.

## Working with git — one binary file, several writers
Git cannot merge two different changes to an `.xlsx` file. MISTER PLIS merges cell by cell (by `label_no` and
column) when it syncs, but people and agents should still:
- `git pull` immediately before editing the workbook, then commit and push immediately after.
- Make one logical change per commit and name the reagent in the message, e.g.
  `label_no 1 acetone: storage_exact_location = cabinet A, top shelf`.
- If a push is rejected, pull first. If the workbook then conflicts, take GitHub's version
  (`git checkout --theirs reagents.xlsx`), make your change again, run `export_csv.py` and commit.

## Notes from the lab (`info/`) — turning them into corrections
Instead of editing, people send remarks from MISTER PLIS: "the Sigma acetone moved to cabinet 3", "only two
bottles left", or a pasted transcript of a walk round the lab. Each note is a file `info/<yyyymmdd-hhmmss>-<id>.json`:

```json
{"id": "20261105-174012-a1b2", "text": "Only two bottles of acetone left", "user": "Ola",
 "created": 1793900000, "reagent": "1", "reagent_name": "acetone", "page": "/reagents/1", "status": "new"}
```

A note may also have `files` (photos, PDFs… attached in MISTER PLIS: `[{"name", "path", "type", "size"}]`, the files in
`info/files/<note id>/`) and a `thread`: the conversation under it — an agent's messages and questions, people's
replies and answers (the format: MISTER PLIS's docs/FORMATS.md; how the inventory agent uses it: INVENTORY_AGENT.md).
A note from `MISTER PLIS` itself may say a row was renumbered in a sync, or that the same cells were changed in the
lab and on GitHub at the same time (GitHub's values kept, the lab's listed in the note).

`reagent` holds the `label_no` when the note was sent from that reagent's page; a note sent from a consumable's page
has `consumable` (the `item_no`) and `consumable_name` instead. Both are empty for general notes and transcripts. To work through the notes:
1. Read every note with `"status": "new"`, oldest first.
2. Correct the workbook:
   - moved → `storage_exact_location`
   - running low → `producer_N_to_order` and `producer_N_order_amount`
   - opened → `producer_N_opened_date`
   - used up, or "we no longer have the Sigma one" → that producer's `producer_N_containers_count` = 0; the other
     producers' slots stay as they are
   - thrown away → `is_disposed` and `disposed_date`
   - a new bottle found → a new producer slot, or a new row with the next `label_no`
   - borrowed → the borrowing columns
   - "you changed X, it was right before" → put the earlier value back (find it with `git log -p` on the CSV)
3. **Don't guess.** If a note is ambiguous, ask in its `thread` (a message with `"ask"`) and set its `status` to
   `question`; MISTER PLIS shows the question with buttons or an answer field, and sets the note back to `new` when
   someone answers.
4. Set `"status": "done"`, plus `"done_by"` and `"done_at"` (Unix time).
5. Commit the workbook, the CSV and the note together, and name the note's id in the commit message.

Don't delete notes or their files, and don't create new files in `info/` yourself.
