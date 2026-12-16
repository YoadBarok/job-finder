"""1.9.0: the CV quality gate. Evals on two versions of the same (synthetic) career: one that describes a
strong engineer in generic words, and one that proves it. The gate must block the first and pass the second,
catch invented numbers, and enforce the person's own forbidden claims."""
import json, subprocess, sys, tempfile, unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent / "plugins/job-finder/skills/job-finder/scripts"
sys.path.insert(0, str(SCRIPTS))
from review_cv import review  # noqa: E402

CONTACT = [{"t": "Lisbon"}, {"t": "+351 555 0100"}, {"t": "sam@example.com"}, {"t": "linkedin.com/in/samcosta"}]

# What the person's records say (base CV notes, confirmed facts, a manager's recommendation).
FACTS = """Sam designed the billing ledger service, RFC reviewed by the engineering org, live for all customers.
Chose an append-only ledger over the vendor product after a proof of concept.
Took over the payments backend partway through and shipped it with zero bugs.
Found a rounding gap in production, fixed it, checked all 14 production databases: no customer affected.
Built a test-data tool adopted by 40 engineers; flaky tests down 35%.
Cut invoice generation from 9 minutes to 40 seconds. Led a team of 12 support agents."""

# The common failure: every story is there, but in words a recruiter skims past.
GENERIC = {
    "name": "Sam Costa", "headline": "SENIOR SOFTWARE ENGINEER", "contact": CONTACT,
    "profile": "Product-minded senior engineer bridging scalable backend architecture and full-stack delivery. "
               "Leads initiatives from design to production with measurable business impact.",
    "skills": [["Languages", "TypeScript, Node.js, SQL"], ["Data", "PostgreSQL, Kafka, Redis"]],
    "jobs": [{"title": "Software Engineer, Billo", "meta": "Mar 2023 – Present (Lisbon)", "bullets": [
        ["Platform Architecture", "Architected a company-wide ledger platform based on event sourcing (Node.js, PostgreSQL, Kafka)."],
        ["High-Stakes Delivery & Reliability", "Took over backend ownership of a mission-critical initiative, executing a zero-defect release."],
        ["Product Telemetry & Insights", "Defined success metrics, instrumenting dashboards to track engagement."],
        ["Legacy Lifecycle Management", "Stepped in as owner of an unfamiliar service and maintained operational stability."],
        ["Developer Experience", "Built internal test-data tooling to accelerate engineering workflows, adopted by 40 engineers."]]},
             {"title": "Junior Developer, Shopco", "meta": "Jan 2021 – Feb 2023 (Lisbon)", "bullets": [
        ["Performance Engineering", "Refactored invoice generation, slashing runtime from 9 minutes to 40 seconds."]]}]}

# Same facts, written as proof.
PROVEN = {
    "name": "Sam Costa", "headline": "SENIOR SOFTWARE ENGINEER", "contact": CONTACT,
    "profile": "Software engineer who takes billing problems from design doc to production: designed the ledger "
               "service now live for all Billo customers and built test-data tooling 40 engineers adopted "
               "(flaky tests down 35%).",
    "skills": [["Languages", "TypeScript, Node.js, SQL"], ["Data", "PostgreSQL, Kafka, Redis"]],
    "jobs": [{"title": "Software Engineer, Billo", "meta": "Mar 2023 – Present (Lisbon)", "bullets": [
        ["Ledger service, live", "Designed the append-only billing ledger, took the RFC through review with the engineering "
         "org, and shipped it to all customers; chose it over a vendor product after a proof of concept."],
        ["Zero-bug takeover", "Took over the payments backend partway through and shipped it with zero bugs."],
        ["Rounding gap, contained", "Fixed a rounding gap in production and checked all 14 production databases to confirm "
         "no customer was affected."],
        ["Test data for 40 engineers", "Built a test-data tool adopted by 40 engineers across teams; flaky tests dropped 35%."]]},
             {"title": "Junior Developer, Shopco", "meta": "Jan 2021 – Feb 2023 (Lisbon)", "bullets": [
        ["Invoices in 40 s", "Cut invoice generation from 9 minutes to 40 seconds by batching database writes."]]}]}

RULES = {"forbid": [{"pattern": r"\b\d+\+?\s+years\b", "why": "no years-of-experience counts"},
                    {"pattern": r"ledger[^.]{0,40}open[- ]source", "why": "the ledger is not open source"},
                    {"pattern": r"\bbackend engineer\b", "field": "profile", "why": "say software engineer"}]}


def msgs(r):
    return " ".join(i["msg"] for i in r["issues"])


class Gate(unittest.TestCase):
    def test_generic_cv_is_blocked_and_says_why(self):
        r = review(GENERIC, facts=FACTS)
        self.assertLess(r["score"], 85, r["issues"])
        m = msgs(r)
        for needle in ("describes instead of proves", "no proof in the profile", "corporate filler",
                       "name a category, not the work", "first bullet of the most recent role has no result",
                       "not what changed"):
            self.assertIn(needle, m)

    def test_proven_cv_passes(self):
        r = review(PROVEN, facts=FACTS, rules=RULES)
        self.assertEqual(r["fails"], 0, r["issues"])
        self.assertGreaterEqual(r["score"], 85, r["issues"])

    def test_invented_number_fails(self):
        cv = json.loads(json.dumps(PROVEN))
        cv["jobs"][0]["bullets"][3][1] += " Saved ~200 hours a month."
        r = review(cv, facts=FACTS)
        self.assertTrue(any(i["level"] == "FAIL" and "200" in i["msg"] for i in r["issues"]), r["issues"])

    def test_dates_and_facts_numbers_are_not_flagged(self):
        r = review(PROVEN, facts=FACTS)
        self.assertFalse([i for i in r["issues"] if i["where"] == "facts"])

    def test_no_facts_means_no_provenance_check(self):
        cv = json.loads(json.dumps(PROVEN))
        cv["profile"] += " 99% uptime."
        self.assertFalse([i for i in review(cv)["issues"] if i["where"] == "facts"])

    def test_person_rules_fail(self):
        cv = json.loads(json.dumps(PROVEN))
        cv["profile"] = "Backend engineer with 6 years in billing; open-sourced parts of the ledger service."
        r = review(cv, rules=RULES)
        m = " ".join(i["msg"] for i in r["issues"] if i["level"] == "FAIL")
        self.assertIn("no years-of-experience counts", m)
        self.assertIn("say software engineer", m)

    def test_field_rule_ignores_other_fields(self):
        cv = json.loads(json.dumps(PROVEN))
        cv["headline"] = "SENIOR BACKEND ENGINEER"          # allowed: repeats the target role's title
        r = review(cv, rules=RULES)
        self.assertFalse([i for i in r["issues"] if i["where"] == "rules"])

    def test_missing_seniority_evidence(self):
        cv = json.loads(json.dumps(PROVEN))
        cv["profile"] = "Software engineer: built test-data tooling 40 engineers adopted (flaky tests down 35%)."
        cv["jobs"][0]["bullets"] = [["Test data for 40 engineers", "Built a test-data tool adopted by 40 engineers; "
                                     "flaky tests dropped 35%."]]
        self.assertIn("seniority signals", msgs(review(cv)))

    def test_too_many_bullets_in_latest_role(self):
        cv = json.loads(json.dumps(PROVEN))
        cv["jobs"][0]["bullets"] += [["Extra", "Shipped a refund flow used by every customer."]] * 4
        self.assertIn("keep the best 4-7", msgs(review(cv)))

    def test_cli_gate_exit_codes(self):
        with tempfile.TemporaryDirectory() as d:
            good, bad, facts = Path(d, "good.json"), Path(d, "bad.json"), Path(d, "facts.md")
            good.write_text(json.dumps(PROVEN)); bad.write_text(json.dumps(GENERIC)); facts.write_text(FACTS)
            run = lambda f: subprocess.run([sys.executable, str(SCRIPTS / "review_cv.py"), str(f), "--facts",
                                            str(facts), "--rules", str(Path(d, "none.json")), "--gate"],
                                           capture_output=True, text=True)
            ok, ko = run(good), run(bad)
            self.assertEqual(ok.returncode, 0, ok.stdout)
            self.assertIn("GATE PASS", ok.stdout)
            self.assertEqual(ko.returncode, 1, ko.stdout)
            self.assertIn("GATE BLOCKED", ko.stdout)


if __name__ == "__main__":
    unittest.main()
