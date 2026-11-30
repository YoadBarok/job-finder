#!/usr/bin/env python3
"""Google Sheets mode: keep tracker.csv and the person's Google Sheet in step (references/google.md).

tracker.csv stays the working copy. The sheet is where the person reads, applies and changes statuses, often
from a phone. Claude moves data with the Google Sheets connector; this script decides what to write.

  sheet_sync.py init     --data D --spreadsheet-id ID --url URL [--tab Jobs] [--folder-id ID --folder-url URL]
  sheet_sync.py merge    --data D --sheet <get_values result saved to a file> [--out sheet_write.json]
  sheet_sync.py confirm  --data D --sheet <get_values result after writing>
  sheet_sync.py set-cv   --data D --link <job URL> --url <Drive URL of the CV>
  sheet_sync.py format   --data D --sheet-id 0     # requests for update_spreadsheet (header, dropdown, widths)
  sheet_sync.py status   --data D

merge is a three-way merge per job (keyed by the apply link) and per column, against what was last synced:
a cell only the person changed wins, a cell only Claude changed wins, and when both changed the person wins
(and it is reported). Rows they add by hand are tracked; rows they delete are not added back. merge updates
tracker.csv and writes the block to put into the sheet; confirm checks the sheet now shows it and only then
records it as synced, so a failed write never makes the sheet look "newer" than the tracker.
"""
import argparse, csv, datetime as dt, json, os, re, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from jf_config import data_dir  # noqa: E402
import track  # noqa: E402

# sheet header -> tracker field. Status first and the apply link early, so it reads well on a phone.
# "Apply" and "CV" show short clickable labels (=HYPERLINK); the full URL, which rows are matched by, sits in the
# last column. A label reads back as just "Apply"/"CV", so those cells only count as changed when someone pastes a URL.
COLUMNS = [("Status", "status"), ("Company", "company"), ("Role", "role"), ("Apply", "apply"),
           ("CV", "cv"), ("Score", "score"), ("Found", "date_found"), ("Updated", "updated"),
           ("Source", "source"), ("Note", "note"), ("Job URL", "link")]
HEADER = [h for h, _ in COLUMNS]
FIELDS = ["status", "company", "role", "link", "cv", "score", "date_found", "updated", "source", "note"]
LABELS = {"apply": "Apply", "cv": "CV"}
_rgb = lambda h: {k: round(int(h[i:i + 2], 16) / 255, 3) for k, i in (("red", 1), ("green", 3), ("blue", 5))}
GREEN, BLUE, RED = (_rgb("#D9EAD3"), _rgb("#274E13")), (_rgb("#CFE2F3"), _rgb("#0C3461")), (_rgb("#F4CCCC"), _rgb("#990000"))
STATUS_COLORS = {"interviewing": GREEN, "offer": GREEN, "applied": GREEN, "cv-ready": BLUE, "rejected": RED}
ALIASES = {"link": "link", "url": "link", "job link": "link", "job url": "link", "apply link": "apply",
           "apply": "apply", "cv link": "cv", "cv": "cv", "date found": "date_found", "found": "date_found",
           "notes": "note"}
CONFIG, STATE = "google.json", "sheet_state.json"


def today():
    return dt.date.today().isoformat()


def load_json(p: Path, default):
    return json.loads(p.read_text()) if p.exists() else default


def save_json(p: Path, obj):
    os.umask(0o077)
    p.write_text(json.dumps(obj, indent=1, ensure_ascii=False) + "\n")


def load_values(path) -> list:
    """A get_values result: {"values": [[...]]}, a bare 2D list, or a tool result saved to a file ([{type,text}])."""
    raw = Path(path).read_text().strip()
    data = json.loads(raw) if raw else {}
    if isinstance(data, list) and data and isinstance(data[0], dict) and "text" in data[0]:
        data, _ = json.JSONDecoder().raw_decode(data[0]["text"].lstrip())
        if isinstance(data, str):
            data = json.loads(data)
    if isinstance(data, dict):
        for k in ("values", "valueRanges"):
            if k in data:
                data = data[k]
                break
        else:
            data = []  # an empty range comes back with no "values" key
    if data and isinstance(data[0], dict) and "values" in data[0]:  # batch read: take the first range
        data = data[0]["values"]
    return [[("" if c is None else str(c)) for c in row] for row in (data or [])]


def header_map(header):
    """Column index -> tracker field, by header name (the person may reorder or add columns)."""
    names = {h.lower(): f for h, f in COLUMNS}
    out = {}
    for i, h in enumerate(header):
        k = h.strip().lower()
        f = names.get(k) or ALIASES.get(k)
        if f and f not in out.values():
            out[i] = f
    return out


def cell(field, v):
    """A value for update_values (which parses like typing in the UI): keep dates, links and text as text."""
    v = "" if v is None else str(v)
    if field == "score":
        return int(v) if re.fullmatch(r"\d{1,3}", v) else v
    if v == "":
        return ""
    if field in LABELS and re.match(r"^https?://", v):
        return '=HYPERLINK("%s","%s")' % (v.replace('"', '%22'), LABELS[field])
    return "'" + v  # an apostrophe stores text as typed: no dates, numbers or formulas from job titles


def norm(field, v):
    v = (v or "").strip()
    if field == "status":
        v = v.lower()
    if field == "score":
        v = re.sub(r"\.0+$", "", v)
    return v


def merge(rows, cvs, values, base, deleted):
    """Returns (merged tracker rows, cv map, sheet rows to write, report)."""
    rep = {"from_sheet": [], "from_tracker": [], "conflicts": [], "added_by_person": [], "new_rows": 0,
           "deleted_by_person": [], "bad_status": []}
    by_link = {r["link"]: r for r in rows}
    header = values[0] if values else []
    hmap = header_map(header) if header else {}
    if values and not {"link", "apply"} & set(hmap.values()):
        sys.exit("the sheet has no 'Job URL' column; fix the header row (see references/google.md)")
    migrate = bool(values) and "link" not in hmap.values()  # 1.6.0 layout: URLs in "Apply link"
    read_map = {i: ("link" if f == "apply" and migrate else f) for i, f in hmap.items()}
    if not header or migrate:
        header = HEADER[:]
        hmap = {i: f for i, f in enumerate(f for _, f in COLUMNS)}
    rep["migrated"] = migrate
    out_rows, seen = [], set()

    for row in values[1:]:
        s = {f: (row[i] if i < len(row) else "") for i, f in read_map.items()}
        for f in LABELS:  # a label means "unchanged"; a pasted URL is a real value
            if f in s and not re.match(r"^https?://", s[f].strip()):
                del s[f]
        if s.get("apply") and not s.get("link", "").strip():
            s["link"] = s["apply"]
        s.pop("apply", None)
        link = s.get("link", "").strip()
        if not link:
            out_rows.append(None)  # a blank or note row: leave it alone
            continue
        seen.add(link)
        local = by_link.get(link)
        if local is None:
            if link in base:  # tracked before but gone from tracker.csv: keep what the sheet has
                out_rows.append(None)
                continue
            st = norm("status", s.get("status"))
            new = {k: "" for k in track.COLS}
            new.update(company=s.get("company", "").strip() or "?", role=s.get("role", "").strip() or "?",
                       link=link, score=norm("score", s.get("score")), date_found=s.get("date_found") or today(),
                       source="pasted", status=st if st in track.STATUSES else "found", updated=today(),
                       note=s.get("note", "").strip())
            if st and st not in track.STATUSES:
                rep["bad_status"].append(f"{new['company']}: '{s.get('status')}'")
            rows.append(new); by_link[link] = new
            if s.get("cv"):
                cvs[link] = s["cv"].strip()
            rep["added_by_person"].append(f"{new['company']} - {new['role']}")
            out_rows.append(link)
            continue
        b = base.get(link, {})
        changed = []
        for f in FIELDS:
            if f not in s:
                continue
            lv = norm(f, cvs.get(link, "") if f == "cv" else local.get(f, ""))
            sv, bv = norm(f, s[f]), norm(f, b.get(f, lv))
            if sv == lv:
                continue
            person, claude = sv != bv, lv != bv
            if f == "status" and person and sv not in track.STATUSES:
                rep["bad_status"].append(f"{local['company']}: '{s[f]}'")
                continue
            if person:  # the person changed it (alone, or both did: the person wins)
                if claude:
                    rep["conflicts"].append(f"{local['company']} {f}: sheet '{sv}' kept over tracker '{lv}'")
                if f == "cv":
                    cvs[link] = s[f].strip()
                else:
                    local[f] = s[f].strip() if f != "status" else sv
                changed.append(f)
        if changed:
            if set(changed) - {"updated"}:
                local["updated"] = today()
            rep["from_sheet"].append(f"{local['company']}: " + ", ".join(changed))
        out_rows.append(link)

    for link, b in base.items():
        if link not in seen and link not in deleted and values:
            deleted.append(link)
            rep["deleted_by_person"].append(f"{b.get('company', '?')} - {b.get('role', '?')}")
    for r in rows:  # tracker rows the sheet hasn't seen yet go at the bottom
        if r["link"] and r["link"] not in seen and r["link"] not in deleted:
            out_rows.append(r["link"]); seen.add(r["link"]); rep["new_rows"] += 1

    def sheet_row(link):
        r = by_link[link]
        vals = {f: (cvs.get(link, "") if f == "cv" else r.get(f, "")) for f in FIELDS}
        vals["apply"] = link
        return [cell(hmap[i], vals[hmap[i]]) if i in hmap else None for i in range(len(header))]

    block = [sheet_row(l) if l else [None] * len(header) for l in out_rows]
    if migrate:  # rows the old layout had but we can't place: keep their spot empty rather than shift rows
        block = [b if b is not None else [None] * len(header) for b in block]
    expect = {l: {f: norm(f, (cvs.get(l, "") if f == "cv" else by_link[l].get(f, ""))) for f in FIELDS}
              for l in out_rows if l}
    rep["from_tracker"] = sorted({by_link[l]["company"] for l in out_rows if l and base.get(l) and
                                  any(norm(f, base[l].get(f, "")) != expect[l][f] for f in FIELDS)})
    return rows, cvs, header, block, expect, rep


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["init", "merge", "confirm", "set-cv", "format", "status"])
    ap.add_argument("--data"); ap.add_argument("--sheet"); ap.add_argument("--out")
    ap.add_argument("--spreadsheet-id"); ap.add_argument("--url"); ap.add_argument("--tab", default="Jobs")
    ap.add_argument("--folder-id"); ap.add_argument("--folder-url"); ap.add_argument("--link")
    ap.add_argument("--sheet-id", type=int, default=0)
    a = ap.parse_args()
    d = data_dir(a.data)
    cfg_p, st_p, tr_p = d / CONFIG, d / STATE, d / "tracker.csv"
    cfg = load_json(cfg_p, {})

    if a.cmd == "init":
        if not a.spreadsheet_id:
            sys.exit("init needs --spreadsheet-id (and --url)")
        cfg.update(mode="google", spreadsheetId=a.spreadsheet_id, url=a.url or cfg.get("url", ""), tab=a.tab)
        if a.folder_id:
            cfg.update(cvFolderId=a.folder_id, cvFolderUrl=a.folder_url or "")
        cfg.setdefault("cv", {})
        save_json(cfg_p, cfg)
        print(f"Google Sheets mode on: {cfg_p.name} saved. Next: merge with the (empty) sheet, write, confirm.")
        return
    if cfg.get("mode") != "google":
        sys.exit("Google Sheets mode is off for this folder (no google.json). Run `sheet_sync.py init` first.")
    tab = cfg.get("tab", "Jobs")
    qtab = "'" + tab.replace("'", "''") + "'"

    if a.cmd == "status":
        st = load_json(st_p, {})
        print(json.dumps({"url": cfg.get("url"), "tab": tab, "cvFolder": cfg.get("cvFolderUrl"),
                          "lastSynced": st.get("synced"), "rows": len(st.get("rows", {})),
                          "cvLinks": len(cfg.get("cv", {}))}, indent=1))
        return

    if a.cmd == "set-cv":
        if not (a.link and a.url):
            sys.exit("set-cv needs --link and --url")
        if not any(r["link"] == a.link for r in track.load(tr_p)):
            sys.exit(f"not tracked: {a.link}")
        cfg.setdefault("cv", {})[a.link] = a.url
        save_json(cfg_p, cfg)
        print("CV link saved; it goes into the sheet on the next merge.")
        return

    if a.cmd == "format":
        n = len(COLUMNS)
        widths = {"Status": 110, "Company": 150, "Role": 280, "Apply": 70, "CV": 50, "Score": 60,
                  "Found": 95, "Updated": 95, "Source": 150, "Note": 320, "Job URL": 120}
        reqs = [
            {"updateSheetProperties": {"properties": {"sheetId": a.sheet_id, "title": tab,
                                                      "gridProperties": {"frozenRowCount": 1}},
                                       "fields": "title,gridProperties.frozenRowCount"}},
            {"repeatCell": {"range": {"sheetId": a.sheet_id, "startRowIndex": 0, "endRowIndex": 1,
                                      "startColumnIndex": 0, "endColumnIndex": n},
                            "cell": {"userEnteredFormat": {"textFormat": {"bold": True},
                                                           "backgroundColor": {"red": 0.93, "green": 0.93, "blue": 0.93}}},
                            "fields": "userEnteredFormat.textFormat.bold,userEnteredFormat.backgroundColor"}},
            {"setDataValidation": {"range": {"sheetId": a.sheet_id, "startRowIndex": 1, "startColumnIndex": 0,
                                             "endColumnIndex": 1},
                                   "rule": {"condition": {"type": "ONE_OF_LIST",
                                                          "values": [{"userEnteredValue": s} for s in track.STATUSES]},
                                            "strict": True, "showCustomUi": True}}},
        ] + [{"updateDimensionProperties": {"range": {"sheetId": a.sheet_id, "dimension": "COLUMNS",
                                                      "startIndex": i, "endIndex": i + 1},
                                            "properties": {"pixelSize": widths[h]}, "fields": "pixelSize"}}
             for i, h in enumerate(HEADER)] + [
            {"repeatCell": {"range": {"sheetId": a.sheet_id, "startRowIndex": 0, "startColumnIndex": n - 1, "endColumnIndex": n},
                            "cell": {"userEnteredFormat": {"wrapStrategy": "CLIP"}}, "fields": "userEnteredFormat.wrapStrategy"}}] + [
            {"addConditionalFormatRule": {"index": i, "rule": {
                "ranges": [{"sheetId": a.sheet_id, "startRowIndex": 1, "startColumnIndex": 0, "endColumnIndex": 1}],
                "booleanRule": {"condition": {"type": "TEXT_EQ", "values": [{"userEnteredValue": s}]},
                                "format": {"backgroundColor": STATUS_COLORS[s][0],
                                           "textFormat": {"foregroundColor": STATUS_COLORS[s][1]}}}}}}
            for i, s in enumerate(STATUS_COLORS)]
        print(json.dumps({"requests": reqs}, indent=1))
        return

    if not a.sheet:
        sys.exit(f"{a.cmd} needs --sheet <file with the get_values result for {qtab}!A:Z>")
    values = load_values(a.sheet)
    st = load_json(st_p, {"rows": {}, "deleted": []})

    if a.cmd == "merge":
        rows = track.load(tr_p)
        cvs = dict(cfg.get("cv", {}))
        rows, cvs, header, block, expect, rep = merge(rows, cvs, values, st.get("rows", {}), st.setdefault("deleted", []))
        track.save(tr_p, rows)
        cfg["cv"] = cvs
        save_json(cfg_p, cfg)
        st["pending"] = {"rows": expect, "deleted": st["deleted"]}
        save_json(st_p, st)
        write = ({"range": f"{qtab}!A2", "values": block} if values and not rep["migrated"] else
                 {"range": f"{qtab}!A1", "values": [header] + block})
        out = Path(a.out) if a.out else d / "sheet_write.json"
        save_json(out, write)
        rep["write"] = {"file": str(out), "range": write["range"], "rows": len(write["values"])}
        print(json.dumps(rep, indent=1, ensure_ascii=False))
        return

    if a.cmd == "confirm":
        pend = st.get("pending")
        if not pend:
            sys.exit("nothing to confirm (run merge first)")
        hmap = header_map(values[0]) if values else {}
        got = {}
        for row in values[1:]:
            s = {f: (row[i] if i < len(row) else "") for i, f in hmap.items() if f not in LABELS}
            if s.get("link"):
                got[s["link"].strip()] = {f: norm(f, v) for f, v in s.items()}
        bad = [l for l, e in pend["rows"].items()
               if l not in got or any(got[l].get(f, e[f]) != e[f] for f in FIELDS if f in got[l])]
        if bad:
            print(json.dumps({"ok": False, "mismatched_rows": len(bad), "first": bad[:5],
                              "hint": "the write didn't land or someone edited meanwhile: run merge again"}, indent=1))
            sys.exit(1)
        st["rows"], st["deleted"] = pend["rows"], pend["deleted"]
        st.pop("pending", None)
        st["synced"] = dt.datetime.now().isoformat(timespec="minutes")
        save_json(st_p, st)
        print(json.dumps({"ok": True, "rows": len(st["rows"]), "synced": st["synced"]}, indent=1))


if __name__ == "__main__":
    main()
