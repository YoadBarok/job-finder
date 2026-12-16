#!/usr/bin/env python3
"""Measurable part of the CV review (references/cv-review.md). Claude does the expert read on top of this.

  python3 scripts/review_cv.py <cv.json> [--pdf "<Name> CV.pdf"] [--jd job.txt] [--keywords "a,b,c"]
                              [--facts base/cv.base.json criteria.md ...] [--rules cv_rules.json]
                              [--gate [--min-score 85]] [--json]

Looks at the CV the way an ATS and a recruiter do: parsing (text order, odd characters, contact details up
top), structure (dates, order, gaps), bullets (verbs, numbers, length, repetition), wording (filler, buzzwords,
pronouns, mixed spelling), substance (does the page prove calibre or only describe it: self-praise in the
profile, corporate filler, category labels, bullets with no result, missing seniority evidence, a weak first
bullet) and, with a job description, keyword and title match. With --facts, every number on the CV must appear
in one of those files (catches invented figures). With --rules (default DATA/cv_rules.json), the person's own
forbidden claims FAIL. Prints a score out of 100, the issues (FAIL blocks saving, WARN should be fixed, TIP is a
judgment call) and exits 1 on any FAIL. --gate also exits 1 below --min-score (default 85): the quality gate
every CV passes before hand-off (references/cv-rubric.md).

It never decides what is true. A missing number is a question for the person, never something to make up.
"""
import argparse, json, re, subprocess, sys
from collections import Counter
from pathlib import Path

WEAK = ["responsible for", "worked on", "helped", "assisted", "participated in", "involved in", "tasked with",
        "duties included", "in charge of", "contributed to", "took part in", "was part of", "handled"]
BUZZ = ["results-driven", "results-oriented", "passionate", "team player", "synergy", "synergies", "go-getter",
        "detail-oriented", "hard-working", "hardworking", "self-starter", "self-motivated",
        "think outside the box", "rockstar", "ninja", "guru", "best-in-class", "world-class", "cutting-edge",
        "state-of-the-art", "seamless", "seamlessly", "robust", "leverage", "leveraged", "leveraging", "utilize",
        "utilized", "utilizing", "proven track record", "highly motivated", "strategic thinker", "game-changer",
        "game-changing", "innovative", "visionary", "excellent communication"]
VAGUE = ["significantly", "greatly", "highly", "various", "numerous", "several", "many", "strictly",
         "substantially", "dramatically", "massively", "etc"]
PRONOUNS = r"\b(I|me|my|mine|we|our|us)\b"
SOFT = ["communication", "teamwork", "leadership skills", "problem solving", "problem-solving", "time management",
        "hard working", "fast learner", "quick learner", "adaptability"]
UK_US = [("organisation", "organization"), ("optimise", "optimize"), ("analyse", "analyze"), ("behaviour", "behavior"),
         ("colour", "color"), ("centre", "center"), ("licence", "license"), ("modelling", "modeling"),
         ("prioritise", "prioritize"), ("utilisation", "utilization")]
MONTHS = "jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec"
DATE_RANGE = re.compile(rf"(?i)\b({MONTHS})[a-z]*\.? (\d{{4}})\s*[–—-]\s*(?:(present|now|current)|({MONTHS})[a-z]*\.? (\d{{4}}))")
METRIC = re.compile(r"(\d|%|\bx\d|\bzero\b|\bhalf\b|\bdoubled?\b|\btripled?\b|\bone\b|\btwo\b|\bthree\b|\bfour\b|\bfive\b|\bten\b)", re.I)
ODD = re.compile(r"[←-⇿☀-➿⬀-⯿-\U0001F000-\U0001FAFF■-◿]")
MON = {m: i for i, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split(), 1)}

# ---- substance: what separates "describes a strong engineer" from "proves one" ----
# Self-description in the profile: a reader can't verify it, so it's skipped.
SELF_PRAISE = ["product-minded", "bridging", "dedicated", "dynamic", "motivated", "proven", "seasoned", "skilled",
               "talented", "expert in", "strong background", "extensive experience", "deep expertise",
               "track record", "measurable business impact", "value-driven", "customer-obsessed"]
# Consultant wording that inflates without informing; reviewers read it as padding or as hiding a small role.
CORPORATE = ["mission-critical", "high-stakes", "high-pressure", "executing", "spearheaded", "slashing", "slashed",
             "drove development", "lifecycle management", "scalable data retrieval", "accelerate", "empowered",
             "best practices", "cross-functional synergy", "operational excellence", "end-to-end solutions",
             "value-add", "orchestrated", "championed", "revolutionized", "pioneered"]
# A function or method name in prose: traceToMixpanel(payload), user.save()
CODE_ID = re.compile(r"\b[A-Za-z_]\w*(?:\.\w+)*\((?:[\w., ]*)\)")
# A label made only of these words names a category, not the work ("Core Product Engineering").
ABSTRACT = set("""api apis architecture architectural core cost cost-optimized data delivery design engineering feature
features frontend backend full-stack governance high-stakes infrastructure insights leadership legacy lifecycle
management modeling operational optimization optimized performance platform product reliability risk scalability
system systems technical telemetry and & of the cache development quality strategy solutions excellence
initiatives impact innovation""".split())
# Evidence of a result: a number, or a word that says what changed.
OUTCOME = re.compile(r"(\d|\bzero\b|\bshipped\b|\blaunched\b|\blive\b|\breleased\b|\bcut\b|\breduc|\bdropp|"
                     r"\bdecreas|\bincreas|\bgrew\b|\brose\b|\bdoubl|\bsaved?\b|\badopted\b|\bunblock|\bso that\b|"
                     r"\bletting\b|\binstead of\b|\bwithout\b|\bno customer\b|\bconfirm|\bprevent|\bremov|\bretir|"
                     r"\bdecommission|\bmigrat)", re.I)
# Seniority evidence: scope beyond one ticket.
SCOPE = {"cross-team": r"cross-team|across teams|several teams|multiple teams|\d+ teams|other teams",
         "org-wide": r"company-wide|org-wide|engineering org|whole company|organi[sz]ation-wide",
         "design": r"\brfc\b|design doc|technical design|architect",
         "ownership": r"\bowned\b|\bowner\b|sole owner|took over|took ownership|inherited",
         "leading": r"\bled\b|\bleading\b|mentor|coach|code review|reviewed",
         "decision": r"chose|instead of|trade-?off|proof of concept|\bpoc\b|decided"}
NUM = re.compile(r"(?<![\w.])~?(\d+(?:[.,]\d+)?)\s*(%|k\b|m\b|ms\b|s\b|x\b)?", re.I)


def bullets_of(job):
    for b in job.get("bullets", []):
        if isinstance(b, (list, tuple)):
            yield (b[0] if len(b) > 1 else ""), (b[-1] or "")
        else:
            yield "", str(b)


def first_verb(text):
    w = re.findall(r"[A-Za-z][A-Za-z-]*", text)
    return w[0].lower() if w else ""


def months(m, y):
    return int(y) * 12 + MON.get(m.lower()[:3], 1)


def tokens(s):
    return re.findall(r"[a-z][a-z0-9+#./-]*[a-z0-9+#]|[a-z]", s.lower())


def jd_keywords(jd: str, limit=25):
    """Likely hard requirements from a job description: tools and terms the posting repeats or capitalises."""
    caps = re.findall(r"\b([A-Z][A-Za-z0-9+#.]*(?:\s[A-Z][A-Za-z0-9+#.]*)?|[A-Z]{2,}[a-z]?s?)\b", jd)
    stop = {"We", "You", "The", "Our", "As", "In", "If", "This", "With", "For", "And", "To", "A", "An", "On", "At",
            "Your", "It", "Is", "Are", "What", "Who", "Why", "How", "About", "Join", "Benefits", "Requirements",
            "Responsibilities", "Nice", "Bonus", "Team", "Role", "Apply", "Remote", "Europe", "EU", "US", "UK"}
    c = Counter(x.strip() for x in caps if x.split()[0] not in stop and len(x) > 1)
    return [k for k, n in c.most_common(limit * 2) if n >= 1][:limit]


def present(term, low):
    t = re.escape(term.lower())
    return re.search(rf"(?<![a-z0-9]){t}(?:s|es)?(?![a-z0-9])", low) is not None


def review(cv, pdf_text=None, jd=None, keywords=None, facts=None, rules=None):
    """facts: text of the files every number must come from; rules: {"forbid": [{"pattern", "why", "field"?}]}."""
    issues = []
    add = lambda level, where, msg: issues.append({"level": level, "where": where, "msg": msg})
    all_text = json.dumps(cv, ensure_ascii=False)
    low = " ".join([cv.get("headline", ""), cv.get("profile", "")] +
                   [" ".join(x) if isinstance(x, list) else str(x) for x in cv.get("skills", [])] +
                   [j.get("title", "") + " " + " ".join(b for _, b in bullets_of(j)) for j in cv.get("jobs", [])] +
                   [json.dumps(cv.get("sections", ""))]).lower()

    # ---- parsing (ATS) ----
    if ODD.search(all_text):
        add("FAIL", "whole CV", "icons, arrows or symbols that ATS parsers drop or garble: " +
            " ".join(sorted(set(ODD.findall(all_text)))))
    contact = " ".join(c.get("t", "") if isinstance(c, dict) else str(c) for c in cv.get("contact", []))
    if not re.search(r"[\w.+-]+@[\w-]+\.[\w.]+", contact):
        add("FAIL", "contact", "no email address in the contact line")
    if not re.search(r"\+?\d[\d ()-]{7,}", contact):
        add("WARN", "contact", "no phone number (most recruiters still call)")
    if not re.search(r"linkedin\.com/in/", contact, re.I):
        add("TIP", "contact", "no LinkedIn URL (plain text, no link) - recruiters check it")
    if pdf_text is not None:
        lines = [l.strip() for l in pdf_text.splitlines() if l.strip()]
        if not lines:
            add("FAIL", "PDF", "no text could be extracted: an ATS would see an empty CV")
        else:
            if cv.get("name", "").split()[0].lower() not in lines[0].lower():
                add("FAIL", "PDF", f"the first line an ATS reads is '{lines[0][:40]}', not the name")
            top = " ".join(lines[:6]).lower()
            if "@" not in top:
                add("WARN", "PDF", "the email isn't in the first lines of the extracted text (header/footer or text box?)")

    # ---- headline and profile ----
    head = cv.get("headline", "")
    if head.count("/") + head.count("|") >= 2:
        add("WARN", "headline", f"'{head}' lists 3+ titles: pick the one that matches the target role (a recruiter "
            "searches for one title; several read as unfocused)")
    prof = cv.get("profile", "")
    pw = len(prof.split())
    if pw > 70:
        add("WARN", "profile", f"{pw} words: keep it to 2-3 lines (40-60 words); it's read in seconds")
    if pw and not METRIC.search(prof):
        add("TIP", "profile", "no concrete anchor (scale, adoption, a result): one true number makes it stick")

    # ---- experience ----
    jobs = cv.get("jobs", [])
    spans, all_bullets, verbs = [], [], Counter()
    formats = set()
    for j in jobs:
        where = j.get("title", "?")[:40]
        m = DATE_RANGE.search(j.get("meta", ""))
        if not m:
            add("WARN", where, f"dates '{j.get('meta', '')}' aren't in 'Mon YYYY – Mon YYYY' form (ATS date parsing)")
        else:
            start = months(m.group(1), m.group(2))
            end = 10**9 if m.group(3) else months(m.group(4), m.group(5))
            spans.append((start, end, where))
            formats.add("long" if re.search(r"(?i)\b(january|february|march|april|june|july|august|september|october|november|december)\b", m.group(0)) else "short")
        bl = list(bullets_of(j))
        if not bl:
            add("WARN", where, "no bullets: say what you achieved there, even in one line")
        for label, b in bl:
            all_bullets.append((where, label, b))
            verbs[first_verb(b)] += 1
    if len(formats) > 1:
        add("WARN", "dates", "month names are written in two styles (Jan vs January)")
    covered = []  # education, projects etc. with dates fill gaps between jobs
    for m in DATE_RANGE.finditer(json.dumps(cv.get("sections", []), ensure_ascii=False)):
        covered.append((months(m.group(1), m.group(2)), 10**9 if m.group(3) else months(m.group(4), m.group(5))))
    for (s1, e1, w1), (s2, e2, w2) in zip(spans, spans[1:]):
        if s2 > s1:
            add("WARN", "order", f"'{w2}' starts after '{w1}': use reverse chronological order")
        elif s1 - min(e2, 10**8) > 6:
            gap_start, gap_end = min(e2, 10**8), s1
            if not any(cs <= gap_start + 1 and ce >= gap_end - 1 for cs, ce in covered):
                add("TIP", "gap", f"{gap_end - gap_start} months between '{w2}' and '{w1}': be ready to explain, "
                    "or add a line (education, a project, a career break)")

    quantified = 0
    for where, label, b in all_bullets:
        lb = b.lower()
        words = len(b.split())
        if METRIC.search(b):
            quantified += 1
        for w in WEAK:
            if lb.startswith(w) or f" {w} " in f" {lb} "[:len(w) + 25]:
                add("WARN", where, f"'{w}' describes duty, not impact: start with what changed - \"{b[:60]}...\"")
                break
        if words > 40:
            add("WARN", where, f"{words}-word bullet (over 2 lines): split it or cut to the result - \"{b[:50]}...\"")
        if re.search(r"\b\w+ing\b", b.split()[0] if b.split() else "") and first_verb(b).endswith("ing"):
            add("TIP", where, f"starts with an -ing word; lead with a past-tense verb - \"{b[:50]}...\"")
        if label and len(label.split()) > 5:
            add("TIP", where, f"label '{label}' is long; 2-4 words scan faster")
    if all_bullets:
        share = quantified / len(all_bullets)
        if share < 0.5:
            add("WARN", "bullets", f"only {quantified} of {len(all_bullets)} bullets have a number (target: half or more). "
                "Ask the person for real figures (users, engineers, %, time, money, scale); never estimate one")
    for v, n in verbs.items():
        if v and n >= 3:
            add("WARN", "bullets", f"{n} bullets start with '{v}': vary the verbs")

    # ---- wording ----
    for w in BUZZ:
        if present(w, low):
            add("WARN", "wording", f"'{w}' is filler recruiters skip: replace with the specific thing")
    for w in VAGUE:
        if present(w, low):
            add("TIP", "wording", f"'{w}' is vague: a number or a concrete detail says more")
    if re.search(PRONOUNS, " ".join([prof] + [b for _, _, b in all_bullets])):
        add("WARN", "wording", "uses I/my/we/our: CVs are written without pronouns")
    uk = [a for a, b in UK_US if present(a, low)]
    us = [b for a, b in UK_US if present(b, low)]
    if uk and us:
        add("WARN", "wording", f"mixed UK/US spelling ({', '.join(uk)} vs {', '.join(us)}): pick one")
    words = Counter(t for t in tokens(low) if len(t) > 5)
    for w, n in words.most_common(8):
        if n >= 4 and w not in {"engineering", "software", "engineer", "product", "platform", "service", "services"}:
            add("TIP", "wording", f"'{w}' appears {n} times")

    # ---- substance ----
    proof_text = " ".join([prof] + [b for _, _, b in all_bullets])
    praise = [w for w in SELF_PRAISE if present(w, prof.lower())]
    if praise:
        add("WARN", "profile", f"describes instead of proves ({', '.join(praise)}): replace with what you shipped "
            "and how big it was; a recruiter can't check an adjective")
    if pw and not (METRIC.search(prof) and OUTCOME.search(prof)):
        add("WARN", "profile", "no proof in the profile: name your strongest shipped result with a real number "
            "(scale, adoption, % change) so the 7-second scan has something to remember")
    corp = [w for w in CORPORATE if present(w, proof_text.lower())]
    if corp:
        add("WARN", "wording", f"corporate filler ({', '.join(corp)}): say plainly what you did and what changed")
    vague_labels = [label for _, label, _ in all_bullets
                    if label and all(w in ABSTRACT for w in re.split(r"[\s,()]+", label.lower()) if w)]
    if len(vague_labels) >= 2:
        add("WARN", "labels", f"{len(vague_labels)} bullet labels name a category, not the work: "
            + "; ".join(f"'{l}'" for l in vague_labels[:6]) + ". The labels are what a 7-second scan reads: name "
            "the thing you built or its result (e.g. 'Checkout rebuild, shipped', 'DB calls -90%')")
    if jobs:
        lead = jobs[0]
        lb_ = list(bullets_of(lead))
        if lb_ and not (METRIC.search(lb_[0][1]) or OUTCOME.search(lb_[0][1])):
            add("WARN", lead.get("title", "?")[:40], "the first bullet of the most recent role has no result: lead "
                "with your strongest shipped outcome, it's the one bullet everyone reads")
        if len(lb_) > 7:
            add("WARN", lead.get("title", "?")[:40], f"{len(lb_)} bullets: keep the best 4-7; every extra one dilutes "
                "the strong ones")
        no_result = [b for _, b in lb_ if not OUTCOME.search(b)]
        if lb_ and len(no_result) * 3 > len(lb_):
            add("WARN", lead.get("title", "?")[:40], f"{len(no_result)} of {len(lb_)} bullets say what you did but "
                "not what changed: add the result (shipped, cut X, adopted by N, so that ...) - \""
                + no_result[0][:60] + "...\"")
        lead_text = " ".join([prof] + [b for _, b in lb_]).lower()
        scope = [k for k, rx in SCOPE.items() if re.search(rx, lead_text)]
        if len(scope) < 3:
            add("WARN", "seniority", f"the latest role shows only {len(scope)} of 6 seniority signals "
                f"({', '.join(scope) or 'none'}); senior readers look for cross-team scope, org-wide reach, design "
                "docs, ownership, leading/reviewing and trade-off decisions")

    # ---- provenance: every number must come from the person's records ----
    if facts is not None:
        fact_nums = {m.group(1).replace(",", ".") for m in NUM.finditer(facts)}
        cv_text = " ".join([head, prof] + [b for _, _, b in all_bullets] +
                           [" ".join(x) if isinstance(x, list) else str(x) for x in cv.get("skills", [])])
        unknown = sorted({m.group(0).strip() for m in NUM.finditer(cv_text)
                          if m.group(1).replace(",", ".") not in fact_nums
                          and not re.fullmatch(r"(19|20)\d\d", m.group(1))})
        if unknown:
            add("FAIL", "facts", f"numbers not found in the base CV or confirmed facts: {', '.join(unknown)}. "
                "Use only figures the person gave; ask for the rest")

    # ---- code identifiers: a reader sees implementation detail, not impact ----
    code = sorted({m.group(0) for _, _, b in all_bullets for m in CODE_ID.finditer(b)} |
                  {m.group(0) for m in CODE_ID.finditer(prof)})
    if code:
        add("WARN", "wording", "code identifiers on the CV: " + ", ".join(code[:4]) + ". Say what it did for the "
            "product or the team instead (\"any feature reports its success with one call\")")

    # ---- the person's own style choices ----
    style = (rules or {}).get("style", {})
    if style.get("bulletLabels") is False:
        labelled = [label for _, label, _ in all_bullets if label]
        if labelled:
            add("WARN", "labels", f"{len(labelled)} bullets start with a bold label ('{labelled[0]}'), and this person "
                "chose no labels: open each bullet with a verb and the named work instead")

    # ---- the person's own rules (forbidden claims) ----
    for r in (rules or {}).get("forbid", []):
        where_text = str(cv.get(r["field"], "")) if r.get("field") else all_text
        m = re.search(r["pattern"], where_text, re.I)
        if m:
            add("FAIL", "rules", f"'{m.group(0)}': {r.get('why', 'forbidden by cv_rules.json')}")

    # ---- skills ----
    skills = cv.get("skills", [])
    from cv_dups import duplicate_skills, skill_items
    items = [n for n, _ in skill_items(skills)]
    dup = duplicate_skills(skills)
    if dup:
        add("FAIL", "skills", "listed twice (remove the repeats): " + ", ".join(dup))
    if len(items) > 40:
        add("TIP", "skills", f"{len(items)} skills: a long list dilutes the strong ones; keep what the target role uses")
    soft = [s for s in SOFT if any(s in i for i in items)]
    if soft:
        add("TIP", "skills", f"soft skills in the skills list ({', '.join(soft)}) carry no weight there: show them in bullets")

    # ---- job match ----
    match = {}
    kws = [k.strip() for k in (keywords or []) if k.strip()]
    if jd:
        kws = kws or jd_keywords(jd)
        title = re.search(r"(?im)^(?:title|role|position)?:?\s*(.{5,80}?(?:engineer|developer|designer|manager|owner|"
                          r"analyst|scientist|lead|architect|tester|qa|specialist|consultant).*)$", jd)
        if title:
            words_t = [w for w in tokens(title.group(1)) if len(w) > 3 and w not in {"senior", "staff", "lead", "principal"}]
            hit = [w for w in words_t if w in head.lower()]
            if words_t and not hit:
                add("TIP", "headline", f"headline shares no words with the job title '{title.group(1).strip()[:60]}': "
                    "use their wording if it's true of you (cv-rules.md headline rule)")
    if kws:
        have = [k for k in kws if present(k, low)]
        miss = [k for k in kws if k not in have]
        match = {"keywords": len(kws), "present": have, "missing": miss,
                 "coverage": round(100 * len(have) / len(kws))}
        if miss:
            add("TIP", "job match", f"keywords from the posting not on the CV: {', '.join(miss[:15])}. Add only the "
                "ones that are true, in the posting's exact wording; the rest are gaps for the notes")

    weights = {"FAIL": 25, "WARN": 6, "TIP": 2}
    score = max(0, 100 - sum(weights[i["level"]] for i in issues))
    stats = {"bullets": len(all_bullets), "quantified": quantified, "profileWords": pw, "skills": len(items)}
    return {"score": score, "fails": sum(i["level"] == "FAIL" for i in issues), "issues": issues,
            "stats": stats, "match": match}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cv"); ap.add_argument("--pdf"); ap.add_argument("--jd"); ap.add_argument("--keywords", default="")
    ap.add_argument("--facts", nargs="*", help="files every number on the CV must come from (base CV, criteria.md)")
    ap.add_argument("--rules", help="the person's forbidden claims (default: DATA/cv_rules.json if it exists)")
    ap.add_argument("--data", default=None, help="data folder for the default --rules")
    ap.add_argument("--gate", action="store_true", help="also fail below --min-score")
    ap.add_argument("--min-score", type=int, default=85)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    cv = json.loads(Path(a.cv).read_text())
    text = None
    if a.pdf:
        try:
            text = subprocess.run(["pdftotext", "-layout", a.pdf, "-"], capture_output=True, text=True, check=True).stdout
        except (FileNotFoundError, subprocess.CalledProcessError):
            text = None
    jd = Path(a.jd).read_text() if a.jd else None
    facts = "\n".join(Path(f).read_text() for f in a.facts) if a.facts else None
    rules_path = Path(a.rules) if a.rules else None
    if rules_path is None:
        try:
            from jf_config import data_dir
            rules_path = data_dir(a.data) / "cv_rules.json"
        except Exception:  # noqa: BLE001 - rules are optional
            rules_path = None
    rules = json.loads(rules_path.read_text()) if rules_path and rules_path.exists() else None
    r = review(cv, text, jd, a.keywords.split(",") if a.keywords else None, facts, rules)
    gate_ok = not r["fails"] and r["score"] >= a.min_score
    r["gate"] = {"minScore": a.min_score, "pass": gate_ok}
    if a.json:
        print(json.dumps(r, indent=1, ensure_ascii=False))
    else:
        for i in sorted(r["issues"], key=lambda i: ["FAIL", "WARN", "TIP"].index(i["level"])):
            print(f"{i['level']:<4}  [{i['where']}] {i['msg']}")
        s = r["stats"]
        print(f"\nbullets with a number: {s['quantified']}/{s['bullets']} | profile {s['profileWords']} words | "
              f"{s['skills']} skills" + (f" | keyword coverage {r['match']['coverage']}%" if r["match"] else ""))
        print(f"score {r['score']}/100 - " + ("blocked: fix every FAIL" if r["fails"] else
                                              "ready for the expert read" if r["score"] >= a.min_score else "needs work"))
        if a.gate:
            print(f"GATE {'PASS' if gate_ok else 'BLOCKED'} (min {a.min_score}, no FAIL)")
    return 1 if r["fails"] or (a.gate and not gate_ok) else 0


if __name__ == "__main__":
    sys.exit(main())
