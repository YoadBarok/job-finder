"""1.6.0: Google Sheets mode (sheet_sync.py): three-way merge between tracker.csv and the person's sheet."""
import json, subprocess, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "plugins/job-finder/skills/job-finder/scripts"
sys.path.insert(0, str(SCRIPTS))
import track  # noqa: E402
from sheet_sync import load_values  # noqa: E402

A, B, C = "https://jobs.example/a", "https://jobs.example/b", "https://jobs.example/c"


def run(d, *args, ok=True):
    p = subprocess.run([sys.executable, str(SCRIPTS / "sheet_sync.py"), *args, "--data", str(d)],
                       capture_output=True, text=True)
    if ok:
        assert p.returncode == 0, p.stderr + p.stdout
    return p


def displayed(write):
    """What get_values would show after the write: apostrophes hidden, nulls keep the old cell."""
    import re
    def show(c):
        c = "" if c is None else str(c)
        m = re.match(r'^=HYPERLINK\("[^"]*","([^"]*)"\)$', c)
        return m.group(1) if m else c.lstrip("'")
    return [[show(c) for c in row] for row in write["values"]]


class SheetSync(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp())
        rows = []
        for link, co, st in [(A, "Acme", "cv-ready"), (B, "Beta", "applied")]:
            rows.append({"company": co, "role": "Senior Engineer", "link": link, "score": "80",
                         "date_found": "2026-11-20", "source": "pasted", "cost_usd": "0", "status": st,
                         "updated": "2026-11-20", "note": ""})
        track.save(self.d / "tracker.csv", rows)
        run(self.d, "init", "--spreadsheet-id", "SID", "--url", "https://docs.google.com/spreadsheets/d/SID")

    def sync(self, sheet_values):
        f = self.d / "read.json"; f.write_text(json.dumps({"values": sheet_values}))
        rep = json.loads(run(self.d, "merge", "--sheet", str(f)).stdout)
        write = json.loads((self.d / "sheet_write.json").read_text())
        return rep, write

    def confirm(self, sheet_values):
        f = self.d / "after.json"; f.write_text(json.dumps({"values": sheet_values}))
        return run(self.d, "confirm", "--sheet", str(f), ok=False)

    def first_sync(self):
        rep, write = self.sync([])
        self.assertEqual(write["range"], "'Jobs'!A1")
        sheet = displayed(write)
        self.assertEqual(self.confirm(sheet).returncode, 0)
        return sheet

    def test_first_sync_writes_header_and_text_safe_cells(self):
        rep, write = self.sync([])
        self.assertEqual(write["values"][0][:4], ["Status", "Company", "Role", "Apply"])
        self.assertEqual(write["values"][0][-1], "Job URL")
        row = write["values"][1]
        self.assertEqual(row[3], '=HYPERLINK("%s","Apply")' % A)
        self.assertEqual(row[-1], "'" + A)
        self.assertEqual(row[0], "'cv-ready")
        self.assertEqual(row[5], 80)              # score stays a number
        self.assertEqual(row[6], "'2026-11-20")   # dates stay text, not locale dates
        self.assertEqual(rep["new_rows"], 2)

    def test_person_edits_win_and_claude_edits_go_out(self):
        sheet = self.first_sync()
        sheet[1][0] = "Applied"                   # person, on the phone (any case)
        sheet[2][9] = "recruiter called"          # person adds a note
        track_rows = track.load(self.d / "tracker.csv")
        track_rows[1]["status"] = "interviewing"  # meanwhile Claude also changes Beta's status
        track.save(self.d / "tracker.csv", track_rows)
        rep, write = self.sync(sheet)
        t = {r["link"]: r for r in track.load(self.d / "tracker.csv")}
        self.assertEqual(t[A]["status"], "applied")
        self.assertEqual(t[B]["note"], "recruiter called")
        self.assertEqual(t[B]["status"], "interviewing")  # only Claude changed it
        self.assertEqual(write["range"], "'Jobs'!A2")
        self.assertEqual(write["values"][1][0], "'interviewing")
        self.assertIn("Beta", rep["from_tracker"])

    def test_conflict_person_wins(self):
        sheet = self.first_sync()
        sheet[1][0] = "skipped"
        rows = track.load(self.d / "tracker.csv"); rows[0]["status"] = "applied"; track.save(self.d / "tracker.csv", rows)
        rep, _ = self.sync(sheet)
        self.assertEqual(track.load(self.d / "tracker.csv")[0]["status"], "skipped")
        self.assertTrue(rep["conflicts"])

    def test_bad_status_is_reported_not_taken(self):
        sheet = self.first_sync()
        sheet[1][0] = "maybe later"
        rep, _ = self.sync(sheet)
        self.assertEqual(track.load(self.d / "tracker.csv")[0]["status"], "cv-ready")
        self.assertTrue(rep["bad_status"])

    def test_rows_added_and_deleted_by_person(self):
        sheet = self.first_sync()
        sheet.append(["found", "Gamma", "Designer", C] + [""] * 7)   # typed in by hand: URL pasted under Apply
        del sheet[2]                                                  # Beta row deleted
        rep, write = self.sync(sheet)
        links = [r["link"] for r in track.load(self.d / "tracker.csv")]
        self.assertIn(C, links)
        self.assertIn(B, links)                       # kept locally ...
        self.assertEqual(rep["new_rows"], 0)          # ... but not written back to the sheet
        self.assertEqual(len(rep["deleted_by_person"]), 1)
        self.assertEqual(len(write["values"]), 2)

    def test_reordered_and_extra_columns_are_respected(self):
        sheet = self.first_sync()
        hdr = sheet[0]
        order = [len(hdr) - 1, 0, 1, 2] + list(range(3, len(hdr) - 1))
        moved = [[r[i] if i < len(r) else "" for i in order] + ["my column"] for r in sheet]
        moved[0][-1] = "Salary guess"
        rep, write = self.sync(moved)
        self.assertEqual(write["values"][0][0], "'" + A)
        self.assertIsNone(write["values"][0][-1])     # their own column is never touched

    def test_confirm_refuses_when_write_did_not_land(self):
        self.sync([])
        self.assertNotEqual(self.confirm([]).returncode, 0)

    def test_cv_link(self):
        self.first_sync()
        run(self.d, "set-cv", "--link", A, "--url", "https://drive.google.com/file/d/X")
        rep, write = self.sync([["Status", "Company", "Role", "Apply", "CV", "Job URL"],
                                ["cv-ready", "Acme", "Senior Engineer", "Apply", "", A],
                                ["applied", "Beta", "Senior Engineer", "Apply", "", B]])
        self.assertEqual(write["values"][0][4], '=HYPERLINK("https://drive.google.com/file/d/X","CV")')
        self.assertEqual(self.confirm(displayed({"values": [["Status", "Company", "Role", "Apply", "CV", "Job URL"]] +
                                                 write["values"]})).returncode, 0)

    def test_migrates_old_layout(self):
        self.first_sync()
        old = [["Status", "Company", "Role", "Apply link", "CV", "Score", "Found", "Updated", "Source", "Note"],
               ["applied", "Acme", "Senior Engineer", A, "", "80", "2026-11-20", "2026-11-20", "pasted", "hi"],
               ["applied", "Beta", "Senior Engineer", B, "", "80", "2026-11-20", "2026-11-20", "pasted", ""]]
        rep, write = self.sync(old)
        self.assertTrue(rep["migrated"])
        self.assertEqual(write["range"], "'Jobs'!A1")
        self.assertEqual(write["values"][0][-1], "Job URL")
        t = {r["link"]: r for r in track.load(self.d / "tracker.csv")}
        self.assertEqual(t[A]["status"], "applied")   # person's edit still taken during migration
        self.assertEqual(t[A]["note"], "hi")

    def test_format_requests_have_status_dropdown(self):
        out = json.loads(run(self.d, "format", "--sheet-id", "0").stdout)
        dv = [r for r in out["requests"] if "setDataValidation" in r][0]["setDataValidation"]
        self.assertIn("applied", [v["userEnteredValue"] for v in dv["rule"]["condition"]["values"]])
        cf = {r["addConditionalFormatRule"]["rule"]["booleanRule"]["condition"]["values"][0]["userEnteredValue"]
              for r in out["requests"] if "addConditionalFormatRule" in r}
        self.assertEqual(cf, {"applied", "interviewing", "offer", "cv-ready", "rejected"})

    def test_needs_init(self):
        d = Path(tempfile.mkdtemp()); (d / "tracker.csv").write_text(",".join(track.COLS) + "\n")
        p = subprocess.run([sys.executable, str(SCRIPTS / "sheet_sync.py"), "status", "--data", str(d)],
                           capture_output=True, text=True)
        self.assertNotEqual(p.returncode, 0)

    def test_load_values_shapes(self):
        f = Path(tempfile.mkdtemp()) / "r.json"
        f.write_text(json.dumps([{"type": "text", "text": json.dumps({"range": "Jobs!A1:B2", "values": [["a", "b"]]})}]))
        self.assertEqual(load_values(f), [["a", "b"]])
        f.write_text(json.dumps({"range": "Jobs!A1:Z1000"}))  # empty range: no "values" key
        self.assertEqual(load_values(f), [])


if __name__ == "__main__":
    unittest.main()
