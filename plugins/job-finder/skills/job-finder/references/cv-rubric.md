# CV quality gate: the minimum standard before any CV is handed over

A CV can pass every format check and still lose: it *describes* a strong person ("product-minded",
"mission-critical", "Core Product Engineering") instead of *proving* one. The gate has two halves, and a CV
needs both before it's called ready, uploaded, tracked as cv-ready or put in an apply kit.

## Half 1: the automated gate (must print GATE PASS)

```
python3 SCRIPTS/review_cv.py cv.json --pdf "<Name> CV.pdf" [--jd posting.txt] --gate \
  --facts DATA/base/cv.base.json DATA/criteria.md [DATA/answers.md, recommendation or other fact files]
```
- **Score ≥ 85 and no FAIL.** WARN costs 6, TIP 2, FAIL 25.
- **Fact provenance (`--facts`):** every number on the CV must appear in a fact file. An invented or
  "rounded up" figure is a FAIL. Fix: use the person's figure, or ask.
- **The person's own rules (`DATA/cv_rules.json`, read automatically):** claims they've forbidden (e.g. a
  feature that isn't released, a years count they don't want, an identity they reject). Shape:
  `{"forbid": [{"pattern": "<regex>", "why": "<the person's reason>", "field": "profile"?}]}`. Any match is a
  FAIL. When the person corrects a claim, add a rule so it can't come back.
- **Substance checks** (WARN): code identifiers in bullets, bold labels when the person chose none
  (`"style": {"bulletLabels": false}`), self-praise in the profile, a profile with no number-backed result, corporate
  filler, category labels instead of named work, a first bullet with no result, bullets with no "what
  changed", fewer than 3 of 6 seniority signals (cross-team, org-wide, design/RFC, ownership, leading/review,
  trade-off decisions), more than 7 bullets in the latest role.
- check_cv.py must also print OK (1 page, no links, forbidden terms, file name, duplicate skills).

## Half 2: the cold read (score it, write it in notes.md)

Read only the rendered page (not your drafting notes), for 7 seconds, as the hiring manager for this role.
Then score each line 0-2. **Pass: 12 or more of 14, and no 0.** A fresh reviewer agent without the drafting
context scores it when one is available; otherwise do it yourself and say so.

| # | Question | 2 | 1 | 0 |
|---|---|---|---|---|
| 1 | After 7 seconds, can you say what they're best at and one result? | yes, both | one | no |
| 2 | Does the page show they work at the level of the headline (scope, ownership, decisions)? | clearly | partly | no |
| 3 | Are the top 3 bullets specific: the thing, how, and what changed? | all 3 | 1-2 | none |
| 4 | Do the labels alone tell a story (named work or results, not categories)? | yes | mixed | no |
| 5 | Are the posting's top 3 requirements visibly evidenced? (base CV: the target role family's) | all 3 | 1-2 | none |
| 6 | Would you believe every line in an interview, with nothing inflated or vague? | yes | 1 doubt | 2+ doubts |
| 7 | Is each top bullet told from the angle this role cares about (product impact vs systems/platform)? | all | some | none |

Write in notes.md under `## CV review`: gate score, the seven scores, the total, verdict (`ready` /
`needs your input`), and the questions for the person.

## What usually fixes a failing CV
- **Lead with proof.** Profile = what they do + the 2 strongest shipped results with their numbers.
- **Name the work in labels.** "Locked Connections, shipped", "Database calls -90%", not "Platform Architecture".
- **Use the third-party evidence.** A manager's recommendation or performance review often holds the best
  stories. Save it as a fact file, turn what it praises into concrete bullets (talks given, people mentored,
  hard problems owned), and pass it to `--facts`. Quotes themselves usually fit a cover letter or an outreach
  note better than the CV: no study shows quotes on a CV help, and the space buys a stronger bullet.
- **Drop hygiene bullets.** "Zero bugs" or "fixed an incident" with no scale, blast radius or prevention step
  reads as the job's baseline, not an achievement.
- **Cut to the best 4-7 bullets** for the latest role; old roles get 1-2.
- **Missing number → ask**, never estimate.
