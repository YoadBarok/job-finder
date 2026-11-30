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
