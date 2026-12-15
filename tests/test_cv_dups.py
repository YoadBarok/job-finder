"""1.8.7: a skill listed twice is a hard failure in every CV check (JSON review and PDF check)."""
import json, sys, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "plugins/job-finder/skills/job-finder/scripts"))
from cv_dups import duplicate_skills, skills_section  # noqa: E402
from review_cv import review  # noqa: E402
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_review_cv import GOOD  # noqa: E402

# The real miss: tailoring added a Delivery line but left the same tools in Cloud & Data.
REPEATED = [["Distributed Systems", "Event-Driven Architecture (RabbitMQ), REST, GraphQL, caching (Redis)."],
            ["Delivery & Operations", "Staged rollouts with Feature Flags (GrowthBook), Datadog, CircleCI, code review."],
            ["Cloud & Data", "AWS, Kubernetes, PostgreSQL, MySQL, Redis, CircleCI, Datadog."]]

PDF_TEXT = """DANA LEVI
PROFILE
   Backend engineer.
SKILLS
   Delivery & Operations: Feature Flags (GrowthBook), Datadog, CircleCI, automated
   testing, code review.
   Cloud & Data: AWS, Kubernetes, PostgreSQL, Node.js, circleci.
EMPLOYMENT HISTORY
   Senior Engineer, Payly | Mar 2021 - Present
   Datadog dashboards for the ledger API.
"""


class CvDups(unittest.TestCase):
    def test_finds_repeats_inside_parentheses_and_any_case(self):
        self.assertEqual(set(duplicate_skills(REPEATED)), {"Redis", "Datadog", "CircleCI"})

    def test_clean_list_and_dotted_names(self):
        self.assertEqual(duplicate_skills([["Lang", "Node.js, TypeScript, Vue.js"], ["Data", "Redis, PostgreSQL"]]), [])
        self.assertEqual(duplicate_skills(["Node.js, Express", "Data: Redis via node.js"]), ["Node.js"])

    def test_pdf_skills_section_joins_wrapped_lines_and_stops_at_next_heading(self):
        sk = skills_section(PDF_TEXT)
        self.assertEqual(len(sk), 2)
        self.assertIn("testing, code review.", sk[0])
        self.assertEqual(duplicate_skills(sk), ["CircleCI"])  # Datadog in a bullet below is fine

    def test_review_fails_on_duplicate_skills(self):
        cv = json.loads(json.dumps(GOOD))
        cv["skills"] = REPEATED
        r = review(cv)
        fails = [i["msg"] for i in r["issues"] if i["level"] == "FAIL"]
        self.assertTrue(any("listed twice" in m and "Redis" in m for m in fails), r["issues"])
        self.assertEqual(review(GOOD)["fails"], 0)


if __name__ == "__main__":
    unittest.main()
