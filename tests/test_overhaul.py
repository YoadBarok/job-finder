"""1.10.0: years gate, advantage boost, code identifiers, no-label style, outreach note in the apply kit."""
import copy, datetime as dt, json, subprocess, sys, tempfile, unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent / "plugins/job-finder/skills/job-finder/scripts"
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import poll_boards as pb  # noqa: E402
from review_cv import review  # noqa: E402
from test_cv_gate import PROVEN, FACTS  # noqa: E402


def job(text, title="Senior Software Engineer"):
    return {"title": title, "text": text, "age_days": 20, "eligibility": []}


class YearsGate(unittest.TestCase):
    def test_reads_hard_requirement_and_ignores_soft_lines(self):
        self.assertEqual(pb.required_years("You have 7+ years of professional software engineering experience."), 7)
        self.assertEqual(pb.required_years("5 or more years of experience with Node.js"), 5)
        self.assertIsNone(pb.required_years("Nice to have: 8+ years of experience in Go."))
        self.assertIsNone(pb.required_years("We are 10 years old and growing."))

    def test_years_since(self):
        self.assertEqual(pb.years_since("2022-04", dt.date(2026, 12, 16)), 4)
        self.assertIsNone(pb.years_since(""))

    def test_penalty_and_skip(self):
        start = f"{dt.date.today().year - 4}-01"
        s = {"swStart": start, "titleInclude": ["software engineer"], "strongKeywords": ["apis"]}
        base, _ = pb.score(job("Build APIs."), s)
        near, why = pb.score(job("Build APIs. 5+ years of experience required."), s)
        far, why_far = pb.score(job("Build APIs. 8+ years of software experience."), s)
        self.assertEqual(base - near, 15, why)
        self.assertIn("screeners may filter", " ".join(why))
        self.assertIn("skipped unless you override", " ".join(why_far))
        fine, _ = pb.score(job("Build APIs. 3+ years of experience."), s)
        self.assertEqual(fine, base)

    def test_no_gate_without_start_date(self):
        a, _ = pb.score(job("8+ years of experience."), {})
        b, _ = pb.score(job("Build things."), {})
        self.assertEqual(a, b)


class Boost(unittest.TestCase):
    def test_boost_is_capped(self):
        s = {"boostKeywords": ["mcp", "ai agents", "developer experience", "permissions"]}
        plain, _ = pb.score(job("Build APIs."), s)
        many, why = pb.score(job("MCP servers, AI agents, developer experience and permissions."), s)
        self.assertEqual(many - plain, 15, why)

    def test_company_signal_once(self):
        s = {"boostSignals": ["series a", "ai-native"]}
        plain, _ = pb.score(job("Build APIs."), s)
        sig, _ = pb.score(job("We are an AI-native Series A startup."), s)
        self.assertEqual(sig - plain, 5)


class CvStyle(unittest.TestCase):
    def test_code_identifier_warns(self):
        cv = copy.deepcopy(PROVEN)
        cv["jobs"][0]["bullets"][3][1] += " Exposed it as recordTestRun(payload)."
        r = review(cv, facts=FACTS)
        self.assertIn("code identifiers", " ".join(i["msg"] for i in r["issues"]))

    def test_labels_warn_only_when_person_chose_none(self):
        self.assertNotIn("bold label", " ".join(i["msg"] for i in review(PROVEN, facts=FACTS)["issues"]))
        r = review(PROVEN, facts=FACTS, rules={"style": {"bulletLabels": False}})
        self.assertIn("bold label", " ".join(i["msg"] for i in r["issues"]))
        cv = copy.deepcopy(PROVEN)
        for j in cv["jobs"]:
            j["bullets"] = [["", b] for _, b in j["bullets"]]
        r = review(cv, facts=FACTS, rules={"style": {"bulletLabels": False}})
        self.assertNotIn("bold label", " ".join(i["msg"] for i in r["issues"]))


class OutreachNote(unittest.TestCase):
    def test_apply_kit_includes_outreach_note(self):
        with tempfile.TemporaryDirectory() as d:
            Path(d, "notes.md").write_text("# Job\n\n## Cover note draft\n\nHello.\n\n## Outreach note\n\n"
                                           "Hi Ana, I saw the Platform role. I built X. Open to a chat?\n")
            r = subprocess.run([sys.executable, str(SCRIPTS / "apply_kit.py"), d, "--job-url",
                                "https://jobs.lever.co/acme/1", "--data", d], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            out = Path(d, "APPLY.md").read_text()
            self.assertIn("## Outreach note", out)
            self.assertIn("Hi Ana", out)
            self.assertIn("Hello.", out)


if __name__ == "__main__":
    unittest.main()
