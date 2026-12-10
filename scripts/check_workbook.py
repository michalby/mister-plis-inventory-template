"""Check the inventory workbooks before committing them, so the lab website (MISTER PLIS) can still read and sync them.

    python scripts/check_workbook.py                  # exit code 0 = fine, 1 = problems (listed)
    python scripts/check_workbook.py --agent          # the inventory agent: also the columns left to people
    python scripts/check_workbook.py --base <ref>     # compare with another version than origin/main

Checks what MISTER PLIS depends on (see EDITING.md), in every workbook export_csv.py names (the reagents', the
consumables'): the sheets, the header, the key (label_no / item_no), the `columns` sheet, the cell types, no formulas,
the Excel table covering every row, and the CSV being an exact copy.

Then, against GitHub's version (`origin/main`, as fetched by the last `git pull`): no row deleted and no key changed
(every key there is still here), new keys above the largest there, no column or sheet removed or renamed, every note in
info/ readable, no note or note's file deleted, and in a note only `status`, `done_by`, `done_at` and new `thread`
messages changed (the earlier messages as they were). With --agent, also the columns the agent leaves to people
(INVENTORY_AGENT.md: `ghs_verified`, `hazard_priority`, the storage categories and place, borrowing, orders, prices):
changed only where the row's `agent_log` gains a `[note <id>]` line naming that column (a note asked for it).
"""
import argparse
import csv
import datetime as dt
import io
import json
import re
import subprocess
import sys
from pathlib import Path

from openpyxl import load_workbook

sys.path.insert(0, str(Path(__file__).resolve().parent))
from export_csv import BOOKS, csv_val  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
TYPES = {"text", "integer", "number", "boolean", "date", "enum", "list"}
DATE = re.compile(r"^\d{4}-\d{2}(-\d{2})?$")
# the columns the inventory agent leaves to people unless a note asks (INVENTORY_AGENT.md, "Leave these to people")
PROTECTED = re.compile(r"^(ghs_verified|hazard_priority|storage_category_primary|storage_categories|storage_place"
                       r"|storage_exact_location|is_borrowed|borrowed_\w+|order_\w+|producer_\d+_(to_order|order_amount|ordered|price))$")
NOTE_KEYS_CHANGED = {"status", "done_by", "done_at", "thread"}  # what may change in a note (besides new messages)
STATUSES = {"new", "done", "question"}
ASK_KINDS = {"yes_no", "choice", "text"}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--base", default="origin/main", help="the version to compare with (default: origin/main)")
    ap.add_argument("--agent", action="store_true", help="also check the columns the inventory agent leaves to people")
    args = ap.parse_args()
    problems: list[str] = []
    books = [b for i, b in enumerate(BOOKS) if b[0].exists() or (i == 0 and any(x[0].exists() for x in BOOKS))]
    if not books:
        print("no workbook yet — nothing to check")
        return 0
    for xlsx, sheet, out, key in books:
        if not xlsx.exists():
            problems.append(f"{xlsx.name} is missing")
            continue
        problems += [f"{xlsx.name}: {p}" for p in check(xlsx, sheet, out, key)]
    problems += check_notes()
    if _git("rev-parse", "--verify", "-q", args.base + "^{commit}")[0] != 0:
        print(f"(no {args.base} here: not compared with GitHub's version)", file=sys.stderr)
    else:
        problems += check_against(args.base, books, args.agent)
    return report(problems)


def check(XLSX, sheet, CSV, key) -> list[str]:
    problems: list[str] = []
    say = problems.append
    wb = load_workbook(XLSX)  # formulas as written, to find them
    for name in (sheet, "columns"):
        if name not in wb.sheetnames:
            say(f"sheet “{name}” is missing")
    if problems:
        return problems
    ws = wb[sheet]
    header = [c.value for c in ws[1]]
    while header and header[-1] is None:
        header.pop()
    if None in header:
        say("the header row has an empty cell between column names")
    if len(set(header)) != len(header):
        say("two columns have the same name: " + ", ".join(sorted({h for h in header if header.count(h) > 1})))
    for h in header:
        if h is not None and not re.fullmatch(r"[a-z0-9_]+", str(h)):
            say(f"column name “{h}” is not snake_case ASCII")
    if not header or header[0] != key:
        say(f"the first column must be {key}")
    # the columns sheet
    cs = wb["columns"]
    chead = [c.value for c in cs[1]]
    for need in ("column", "type", "values", "label_pl", "label_en", "group"):
        if need not in chead:
            say(f"sheet “columns” has no heading “{need}”")
    meta = {}
    if "column" in chead and "type" in chead:
        for r in cs.iter_rows(min_row=2, values_only=True):
            d = dict(zip(chead, r))
            if d.get("column"):
                meta[d["column"]] = d
        for h in header:
            if h not in meta:
                say(f"column “{h}” has no row in sheet “columns”")
        for k, d in meta.items():
            if k not in header:
                say(f"sheet “columns” describes “{k}”, which is not a column of “{sheet}”")
            if d.get("type") not in TYPES:
                say(f"“{k}”: type “{d.get('type')}” is not one of {', '.join(sorted(TYPES))}")
        order = [k for k in meta if k in header]
        if order != [h for h in header if h in meta]:
            say(f"sheet “columns” is not in the same order as the columns of “{sheet}”")
    # rows
    seen: dict = {}
    last = 1
    for i, row in enumerate(ws.iter_rows(min_row=2, max_col=len(header)), start=2):
        vals = [c.value for c in row]
        if all(v in (None, "") for v in vals):
            continue
        last = i
        rk = vals[0]
        if not isinstance(rk, int) or isinstance(rk, bool):
            say(f"row {i}: {header[0]} “{rk}” is not a whole number")
        elif rk in seen:
            say(f"rows {seen[rk]} and {i}: {header[0]} {rk} used twice")
        else:
            seen[rk] = i
        for h, c in zip(header, row):
            v = c.value
            if c.data_type == "f" or (isinstance(v, str) and v.startswith("=")):
                say(f"row {i} ({h}): a formula — write the value itself")
                continue
            if v in (None, ""):
                if v == "":
                    say(f"row {i} ({h}): an empty string — leave the cell truly empty")
                continue
            t = (meta.get(h) or {}).get("type")
            allowed = [x for x in str((meta.get(h) or {}).get("values") or "").split(";") if x]
            if t == "boolean" and not isinstance(v, bool):
                say(f"row {i} ({h}): “{v}” — must be TRUE or FALSE (a real boolean, not text)")
            elif t in ("integer", "number") and (isinstance(v, bool) or not isinstance(v, (int, float))):
                say(f"row {i} ({h}): “{v}” — must be a number")
            elif t == "integer" and isinstance(v, float) and not v.is_integer():
                say(f"row {i} ({h}): “{v}” — must be a whole number")
            elif t == "date" and (isinstance(v, (dt.date, dt.datetime)) or not DATE.match(str(v))):
                say(f"row {i} ({h}): “{v}” — dates are text yyyy-mm-dd")
            elif t == "enum" and allowed and v not in allowed:
                say(f"row {i} ({h}): “{v}” is not one of {';'.join(allowed)}")
            elif t == "list" and allowed:
                bad = [x for x in str(v).split(";") if x not in allowed]
                if bad or " " in str(v):
                    say(f"row {i} ({h}): “{v}” — ';'-separated, no spaces, only {';'.join(allowed)}")
    # gaps: blank rows between rows
    for i in range(2, last):
        if all(ws.cell(row=i, column=j + 1).value in (None, "") for j in range(len(header))):
            say(f"row {i} is blank but rows follow it — no blank rows")
    # the Excel table
    t = ws.tables[sheet] if sheet in ws.tables else None
    if t is not None:
        end = int(re.search(r"(\d+)$", t.ref).group(1))
        if end < last:
            say(f"the Excel table “{sheet}” ends at row {end}, but rows go on to row {last} — extend it")
        if t.ref.split(":")[1].rstrip("0123456789") != ws.cell(row=1, column=len(header)).column_letter:
            say(f"the Excel table “{sheet}” doesn't end at the last column ({header[-1]}) — extend it")
    # the CSV copy: exactly the sheet (an empty or cut-short CSV is not a copy)
    try:
        rows = list(csv.reader(open(CSV, encoding="utf-8", newline="")))
    except OSError:
        say(f"{CSV.name} is missing — run: python scripts/export_csv.py")
        return problems
    data = load_workbook(XLSX, read_only=True, data_only=True)[sheet]
    want = [header] + [[csv_val(v) for v in r[:len(header)]] for r in data.iter_rows(min_row=2, values_only=True) if r[0] is not None]
    want = [[str(x) for x in r] for r in want]
    if rows != want:
        say(f"{CSV.name} is not an exact copy of the sheet ({len(rows)} lines, the sheet has {len(want)}) — run: "
            "python scripts/export_csv.py")
    return problems


# ---- the notes from the lab ------------------------------------------------------------------------------------

def check_notes() -> list[str]:
    """Every note in info/ readable, as MISTER PLIS writes it (its docs/FORMATS.md)."""
    problems: list[str] = []
    for p in sorted((ROOT / "info").glob("*.json")):
        name = f"info/{p.name}"
        try:
            note = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError) as e:
            problems.append(f"{name}: not valid JSON ({e})")
            continue
        if not isinstance(note, dict):
            problems.append(f"{name}: not a JSON object")
            continue
        if note.get("id") not in (None, p.stem):
            problems.append(f"{name}: its id “{note.get('id')}” is not its file name")
        if note.get("status") not in STATUSES:
            problems.append(f"{name}: status “{note.get('status')}” is not one of {', '.join(sorted(STATUSES))}")
        done_at = note.get("done_at")
        if done_at is not None and (isinstance(done_at, bool) or not isinstance(done_at, (int, float))):
            problems.append(f"{name}: “done_at” is a time in Unix seconds (a number)")
        thread = note.get("thread", [])
        if not isinstance(thread, list):
            problems.append(f"{name}: thread is not a list")
            thread = []
        ids = [m.get("id") for m in thread if isinstance(m, dict)]
        if len(ids) != len(thread) or not all(ids) or len(set(ids)) != len(ids):
            problems.append(f"{name}: every thread message needs its own id")
        for m in thread:
            if not isinstance(m, dict):
                continue
            if m.get("from") not in ("agent", "person"):
                problems.append(f"{name}: message {m.get('id')}: “from” is agent or person")
            for what, t in (("at", m.get("at")), ("answer.at", (m.get("answer") or {}).get("at") if isinstance(m.get("answer"), dict) else None)):
                if t is not None and (isinstance(t, bool) or not isinstance(t, (int, float))):
                    problems.append(f"{name}: message {m.get('id')}: “{what}” is a time in Unix seconds (a number)")
            ask = m.get("ask")
            if ask is not None and (not isinstance(ask, dict) or ask.get("kind") not in ASK_KINDS
                                    or (ask.get("kind") == "choice" and not ask.get("options"))):
                problems.append(f"{name}: message {m.get('id')}: “ask” is {{\"kind\": yes_no | choice (with options) | text}}")
        files = [f for f in note.get("files") or [] if isinstance(f, dict)]
        files += [f for m in thread if isinstance(m, dict) for f in m.get("files") or [] if isinstance(f, dict)]
        for f in files:
            if not (ROOT / str(f.get("path") or "")).is_file():
                problems.append(f"{name}: its file {f.get('path')} is missing")
    return problems


# ---- against GitHub's version ----------------------------------------------------------------------------------

def _git(*args: str) -> tuple[int, bytes]:
    r = subprocess.run(["git", *args], cwd=ROOT, capture_output=True)
    return r.returncode, r.stdout


def _read(src, sheet: str, key: str) -> tuple[list[str], dict, list[str]]:
    """(header, {key: {column: value as in the CSV}}, sheet names) of one version of a workbook."""
    wb = load_workbook(src, read_only=True, data_only=True)
    if sheet not in wb.sheetnames:
        return [], {}, wb.sheetnames
    it = wb[sheet].iter_rows(values_only=True)
    header = [h for h in next(it, []) if h is not None]
    rows = {}
    if key in header:
        ki = header.index(key)
        for r in it:
            r = list(r)[:len(header)]
            if ki < len(r) and r[ki] is not None:
                rows[str(csv_val(r[ki]))] = dict(zip(header, (str(csv_val(v)) for v in r)))
    return header, rows, wb.sheetnames


def _asked(before: dict, now: dict, col: str) -> bool:
    """The row's agent_log gained a line from a note ([note <id>]) naming this column."""
    old, new = str(before.get("agent_log") or ""), str(now.get("agent_log") or "")
    added = new[: len(new) - len(old)] if old and new.endswith(old) else new.replace(old, "")
    return any("[note " in line and col in line for line in added.splitlines())


def check_against(base: str, books: list, agent: bool) -> list[str]:
    problems: list[str] = []
    for xlsx, sheet, _out, key in books:
        rel = xlsx.relative_to(ROOT).as_posix()
        code, data = _git("show", f"{base}:{rel}")
        if code != 0 or not xlsx.exists():
            continue  # new here, or missing (said above)
        say = lambda s, name=xlsx.name: problems.append(f"{name}: {s}")  # noqa: E731
        h0, before, sheets0 = _read(io.BytesIO(data), sheet, key)
        h1, now, sheets1 = _read(xlsx, sheet, key)
        for s in sheets0:
            if s not in sheets1:
                say(f"sheet “{s}” is gone (it is in {base}): keep the sheets")
        for c in h0:
            if c not in h1:
                say(f"column {c} is gone (it is in {base}): never rename or remove a column")
        for k in before:
            if k not in now:
                say(f"{key} {k} is gone (it is in {base}): rows are never deleted and a {key} never changes "
                    "(is_disposed = TRUE instead)")
        top = max((int(k) for k in before if k.isdigit()), default=0)
        for k in now:
            if k not in before and k.isdigit() and int(k) <= top:
                say(f"{key} {k} is new but not above the largest in {base} ({top}): a new row gets the largest + 1")
        if agent:
            for k in before.keys() & now.keys():
                for c in h0:
                    if PROTECTED.match(c) and c in h1 and before[k].get(c) != now[k].get(c) and not _asked(before[k], now[k], c):
                        say(f"{key} {k}, {c}: “{before[k].get(c)}” → “{now[k].get(c)}”, but this column is left to people "
                            f"unless a note asks (then log it: [note <id>] {c} …)")
    problems += _notes_against(base)
    return problems


def _notes_against(base: str) -> list[str]:
    """No note or note's file deleted; in a note only its status (and who/when) and new messages changed."""
    problems: list[str] = []
    _, listed = _git("ls-tree", "-r", "--name-only", base, "--", "info")
    for path in listed.decode("utf-8", "replace").splitlines():
        here = ROOT / path
        if not here.is_file():
            problems.append(f"{path} is gone (it is in {base}): never delete notes or their files")
            continue
        if not re.fullmatch(r"info/[^/]+\.json", path):
            continue
        try:
            old = json.loads(_git("show", f"{base}:{path}")[1])
            new = json.loads(here.read_text(encoding="utf-8"))
        except ValueError:
            continue  # unreadable: said by check_notes (or broken already on GitHub)
        if not isinstance(old, dict) or not isinstance(new, dict):
            continue
        for k in sorted((old.keys() | new.keys()) - NOTE_KEYS_CHANGED):
            if old.get(k) != new.get(k):
                problems.append(f"{path}: “{k}” changed — in a note change only status, done_by, done_at and thread")
        msgs = {m.get("id"): m for m in new.get("thread") or [] if isinstance(m, dict)}
        for m in old.get("thread") or []:
            if not isinstance(m, dict):
                continue
            now = msgs.get(m.get("id"))
            if now is None:
                problems.append(f"{path}: message {m.get('id')} is gone — never remove a message")
            elif any(now.get(k) != v for k, v in m.items()):
                problems.append(f"{path}: message {m.get('id')} changed — add new messages, never change earlier ones")
    return problems


def report(problems: list[str]) -> int:
    if not problems:
        print("ok — the workbook is fine for MISTER PLIS")
        return 0
    print(f"{len(problems)} problem(s):")
    for p in problems[:200]:
        print("  - " + p)
    return 1


if __name__ == "__main__":
    sys.exit(main())
