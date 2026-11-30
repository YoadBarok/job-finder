"""1.7.0: cloud mode snapshots (cloud_store.py) and Windows helpers."""
import base64, json, os, subprocess, sys, tempfile, unittest, zipfile
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent / "plugins/job-finder/skills/job-finder/scripts"
sys.path.insert(0, str(SCRIPTS))


def run(*args):
    p = subprocess.run([sys.executable, str(SCRIPTS / "cloud_store.py"), *args], capture_output=True, text=True)
    assert p.returncode == 0, p.stderr
    return json.loads(p.stdout)


class CloudSnapshots(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp())
        (self.d / "base").mkdir()
        (self.d / "criteria.md").write_text("# Job search criteria\nrule ✓\n")
        (self.d / "base/cv.base.json").write_text('{"name": "A"}')
        (self.d / "tracker.csv").write_text("company,role,link\n")
        (self.d / "jobs/x").mkdir(parents=True)
        (self.d / "jobs/x/notes.md").write_text("not in the snapshot")
        (self.d / "personal.txt").write_text("never packed")

    def test_round_trip_zip_and_base64_tool_result(self):
        out = run("pack", "--data", str(self.d), "--out-dir", str(self.d / "out"))
        z = zipfile.ZipFile(out["path"])
        self.assertIn("criteria.md", z.namelist())
        self.assertNotIn("personal.txt", z.namelist())
        self.assertFalse(any(n.startswith("jobs/") for n in z.namelist()))
        self.assertTrue(out["fileReference"].startswith("sha256:"))
        for src in (out["path"], self._as_tool_result(out["path"])):
            dst = Path(tempfile.mkdtemp())
            got = run("unpack", "--src", src, "--data", str(dst))
            self.assertEqual((dst / "criteria.md").read_text(), "# Job search criteria\nrule ✓\n")
            self.assertTrue((dst / "jobs").is_dir())
            self.assertIn("base/cv.base.json", got["files"])

    def test_unpack_ignores_unexpected_and_unsafe_paths(self):
        bad = self.d / "bad.zip"
        with zipfile.ZipFile(bad, "w") as z:
            z.writestr("../evil.txt", "x"); z.writestr("criteria.md", "ok"); z.writestr("other/secret.txt", "x")
        dst = Path(tempfile.mkdtemp()) / "w"
        run("unpack", "--src", str(bad), "--data", str(dst))
        self.assertEqual((dst / "criteria.md").read_text(), "ok")
        self.assertFalse((dst.parent / "evil.txt").exists())
        self.assertFalse((dst / "other").exists())

    def _as_tool_result(self, path):
        b = base64.b64encode(Path(path).read_bytes()).decode()
        f = Path(tempfile.mkdtemp()) / "r.json"
        f.write_text(json.dumps([{"type": "text", "text": json.dumps({"content": b})}]))
        return str(f)


class WindowsHelpers(unittest.TestCase):
    def test_python_command_and_soffice(self):
        import jf_config
        self.assertEqual(jf_config.PY, "python" if os.name == "nt" else "python3")
        self.assertTrue(callable(jf_config.soffice_path))
        self.assertIn("~/OneDrive/Documents", jf_config.SEARCH_ROOTS)


if __name__ == "__main__":
    unittest.main()


class CloudSetupContract(unittest.TestCase):
    """What a brand-new cloud user depends on: the domain list matches the code, and a fresh folder round-trips."""
    def test_domains_cover_every_host_the_search_uses(self):
        import re, jf_config
        code = (SCRIPTS / "poll_boards.py").read_text()
        hosts = set(re.findall(r"https://([a-z0-9{}.-]+)", code)) - {"himalayas.app"}  # himalayas: browser-blocked, optional
        allowed = jf_config.BOARD_DOMAINS + jf_config.FEED_DOMAINS
        for h in hosts:
            h = h.replace("{slug}", "*")
            self.assertIn(h, allowed, f"add {h} to BOARD_DOMAINS/FEED_DOMAINS and references/cloud.md")
        cloud = (SCRIPTS.parent / "references/cloud.md").read_text()
        for dom in allowed:
            self.assertIn(dom, cloud)

    def test_fresh_user_folder_round_trips_through_a_snapshot(self):
        d = Path(tempfile.mkdtemp()) / "new"
        subprocess.run([sys.executable, str(SCRIPTS / "configure.py"), "--data", str(d)], capture_output=True, check=True,
                       env={**os.environ, "XDG_CONFIG_HOME": tempfile.mkdtemp()})
        out = run("pack", "--data", str(d), "--out-dir", tempfile.mkdtemp())
        dst = Path(tempfile.mkdtemp()) / "w"
        got = run("unpack", "--src", out["path"], "--data", str(dst))
        for f in ("criteria.md", "search.json", "tracker.csv", "base/cv.base.json", "answers.md"):
            self.assertIn(f, got["files"])


class RecentCandidates(unittest.TestCase):
    def test_recent_search_results_travel_old_ones_dont(self):
        import datetime as dt
        d = Path(tempfile.mkdtemp())
        (d / "candidates").mkdir()
        today = dt.date.today().isoformat()
        (d / "candidates" / f"{today}-shortlist.md").write_text("today")
        (d / "candidates" / "2020-01-01.json").write_text("old")
        (d / "criteria.md").write_text("x")
        out = run("pack", "--data", str(d), "--out-dir", tempfile.mkdtemp())
        names = zipfile.ZipFile(out["path"]).namelist()
        self.assertIn(f"candidates/{today}-shortlist.md", names)
        self.assertNotIn("candidates/2020-01-01.json", names)
        dst = Path(tempfile.mkdtemp())
        run("unpack", "--src", out["path"], "--data", str(dst))
        self.assertEqual((dst / "candidates" / f"{today}-shortlist.md").read_text(), "today")


class SaveGuards(unittest.TestCase):
    def _data(self):
        d = Path(tempfile.mkdtemp())
        (d / "criteria.md").write_text("x"); (d / "tracker.csv").write_text("company,role,link\n")
        return d

    def test_refuses_empty_tracker(self):
        d = self._data(); (d / "tracker.csv").write_text("")
        p = subprocess.run([sys.executable, str(SCRIPTS / "cloud_store.py"), "pack", "--data", str(d)], capture_output=True, text=True)
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("empty", p.stderr)

    def test_refuses_to_overwrite_newer_snapshot(self):
        first = run("pack", "--data", str(self._data()), "--out-dir", tempfile.mkdtemp())
        work = Path(tempfile.mkdtemp())
        run("unpack", "--src", first["path"], "--data", str(work), "--title", first["title"])
        p = subprocess.run([sys.executable, str(SCRIPTS / "cloud_store.py"), "pack", "--data", str(work),
                            "--newest", "jobfinder-data-2099-01-01-0000.zip"], capture_output=True, text=True)
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("newer", p.stderr)
        ok = run("pack", "--data", str(work), "--out-dir", tempfile.mkdtemp(), "--newest", first["title"])
        self.assertTrue(ok["path"].endswith(".zip"))
