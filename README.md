# The lab's inventory

An empty inventory for MISTER PLIS: the lab's reagents and consumables (tips, membranes, vials…), where they are and
what to order — kept as two Excel workbooks in git, so every change is recorded with who made it.

## Start

1. On GitHub, **Use this template → Create a new repository**. Make it **private**: the inventory is the lab's own.
2. Give your MISTER PLIS server a token for it that may **write** (a fine-grained token: this repository only,
   *Contents: Read and write*), on Settings → Server & updates → GitHub access. The server sends each change here.
3. On the server: the setup page (or Settings → Reagents & consumables) → this repository's address → **Sync**. Then,
   **Start an empty inventory** (on the same Settings tab): the server makes the empty workbooks here (`reagents.xlsx` and
   `consumables.xlsx`) and you can add the first items.

## What is here

| File | What it is |
|---|---|
| `reagents.xlsx` | one row per reagent (sheet `reagents`); the `columns` sheet says what each column means |
| `reagents.csv` | the same rows as text, rewritten with every change (easy to read in a diff) |
| `consumables.xlsx`, `consumables.csv` | the same for consumables |
| `mister_plis.json` | how the reagents are shown on the server (file names, list columns, quick filters) |
| `info/` | notes people leave from the lab (e.g. “bottle almost empty”), for correcting the records later |
| `AGENTS.md`, `EDITING.md` | the rules for anyone editing here other than through the server — people in Excel, scripts, agents: what keeps the sync working |
| `INVENTORY_AGENT.md` | the instructions of an inventory agent (e.g. Claude Code, run daily on this repository): it works through the notes, fills in and checks the data from public sources, and logs every change in the `agent_log` column |
| `scripts/export_csv.py`, `scripts/check_workbook.py` | write the CSV copies; check the workbooks (and what changed since GitHub's version) before a push — it must print “ok” |

You can open the workbooks in Excel and change them there too (read EDITING.md first): the server merges both sides
cell by cell when it syncs. When the same cell was changed differently in both places, GitHub's value is kept and the
server's goes into a note in `info/`, so nothing is lost.

The files above other than the workbooks are yours to keep, change or delete: an inventory works without them. Keep
`AGENTS.md`, `EDITING.md` and `scripts/` if people or agents edit the workbooks outside the server.
