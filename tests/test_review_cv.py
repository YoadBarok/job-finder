"""1.8.0: review_cv.py, the measurable half of the expert CV review."""
import json, sys, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "plugins/job-finder/skills/job-finder/scripts"))
from review_cv import review  # noqa: E402

GOOD = {"name": "Dana Levi", "headline": "SENIOR BACKEND ENGINEER",
        "contact": [{"t": "Berlin"}, {"t": "030 555 0100"}, {"t": "dana@example.com"}, {"t": "linkedin.com/in/danalevi"}],
        "profile": "Backend engineer with 8 years building payment APIs in Go and PostgreSQL. Led the move to "
                   "event-driven settlement that now handles 2M transactions a day.",
        "skills": [["Languages", "Go, TypeScript, SQL"], ["Data", "PostgreSQL, Kafka, Redis"]],
        "jobs": [{"title": "Senior Engineer, Payly", "meta": "Mar 2021 – Present (Berlin)",
                  "bullets": [["Settlement", "Wrote the design doc and rebuilt settlement as Kafka events across 3 teams, cutting payout delays from 2 days to 4 hours."],
                              ["Reliability", "Cut p99 latency by 40% by adding Redis caching to the ledger API."],
                              ["Mentoring", "Mentored 3 engineers through their first on-call rotation."]]},
                 {"title": "Engineer, Shopco", "meta": "Jan 2018 – Feb 2021 (Berlin)",
                  "bullets": [["Checkout", "Shipped a new checkout flow used by 1.2M customers a month."]]}]}


class ReviewCv(unittest.TestCase):
    def test_strong_cv_scores_high_without_fails(self):
        r = review(GOOD)
        self.assertEqual(r["fails"], 0, r["issues"])
        self.assertGreaterEqual(r["score"], 90, r["issues"])

    def test_typical_problems_are_flagged(self):
        bad = json.loads(json.dumps(GOOD))
        bad["headline"] = "BACKEND ENGINEER / DATA ENGINEER / TEAM LEAD"
        bad["profile"] = "I am a passionate, results-driven engineer who leverages cutting-edge technology."
        bad["contact"] = [{"t": "Berlin"}, {"t": "★ dana@example.com"}]
        bad["jobs"][0]["bullets"] = [["", "Responsible for the settlement service."], ["", "Worked on various APIs."],
                                     ["", "Helped the team with releases and many other significantly important tasks."]]
        r = review(bad)
        msgs = " ".join(i["msg"] for i in r["issues"])
        self.assertGreater(r["fails"], 0)                     # the star symbol breaks ATS parsing
        for needle in ("3+ titles", "passionate", "results-driven", "I/my/we/our", "'responsible for'",
                       "have a number", "no phone"):
            self.assertIn(needle, msgs)
        self.assertLess(r["score"], 50)

    def test_dates_and_order(self):
        cv = json.loads(json.dumps(GOOD))
        cv["jobs"].reverse()
        cv["jobs"][0]["meta"] = "2018 to 2021"
        msgs = " ".join(i["msg"] for i in review(cv)["issues"])
        self.assertIn("Mon YYYY", msgs)

    def test_job_match(self):
        jd = "Senior Backend Engineer\nWe use Go, Kafka, Kubernetes and Terraform. Experience with Kubernetes is a must."
        r = review(GOOD, jd=jd)
        self.assertIn("Kubernetes", r["match"]["missing"])
        self.assertIn("Go", r["match"]["present"])

    def test_pdf_text_order(self):
        r = review(GOOD, pdf_text="Experience\nDana Levi\ndana@example.com")
        self.assertTrue(any("first line" in i["msg"] for i in r["issues"] if i["level"] == "FAIL"))


if __name__ == "__main__":
    unittest.main()


class GapCoveredBySections(unittest.TestCase):
    def test_dated_education_explains_a_gap(self):
        cv = json.loads(json.dumps(GOOD))
        cv["jobs"][1]["meta"] = "Jan 2016 – Feb 2017 (Berlin)"
        msgs = lambda c: " ".join(i["msg"] for i in review(c)["issues"])
        self.assertIn("months between", msgs(cv))
        cv["sections"] = [{"title": "Education", "items": [["Bootcamp", "Full-stack course (Mar 2017 – Feb 2021)"]]}]
        self.assertNotIn("months between", msgs(cv))
