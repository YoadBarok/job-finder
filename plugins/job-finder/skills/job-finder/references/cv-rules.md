# CV rules

- **Truth only.** Sources of facts: `base/cv.base.json`, background files named in criteria.md, and
  `## Confirmed facts`. Tailoring = choosing, ordering and rephrasing true things. Never invent employers,
  titles, dates, degrees, tools, skills, numbers or outcomes. A requirement they lack → "gap" in notes.
- **Designed vs built vs released.** Write exactly what's true ("designed", "building", "launched"). If a
  background file is ambiguous, ask, then record the answer in Confirmed facts.
- **List every new claim** (not in base CV or Confirmed facts) under "Needs your confirmation" in notes.md.
- **Keep the base layout and length** (one page if the base is one page). Fit by cutting words, not by
  shrinking text. Standard headings, single column, ATS-readable. A tight second page is fine for senior people
  when it adds evidence (recruiters don't penalise two pages for experienced candidates, especially in Europe);
  never pad to fill it.
- **Reframe by angle, not keywords.** First name the role's main focus (product engineer, backend/platform, AI
  tooling, identity, PM...). Then, for each story, use the angle that answers it: product and customer impact
  (the user's pain, adoption, who you worked with, the outcome) or systems and platform (trade-offs, scale,
  reliability, developer speed). Keep stories with both angles in `## Confirmed facts` so this is a choice, not
  invention. Swapping in posting keywords without changing the angle is not tailoring.
- **Bullets:** problem or goal, then what they did, then the measurable outcome. No code identifiers
  (function names): say what it did for the product or team. A bold label before a bullet must name the work or
  result, never a category; some people choose no labels at all (`"style": {"bulletLabels": false}` in
  `DATA/cv_rules.json`), then open with a verb and the named work.
- **Headline:** the target role's title only when it honestly describes the person: drop company levels ("II",
  "L5"), team names ("Agentic Apps") and levels they haven't held ("Staff"). Otherwise use their real title,
  optionally with a true focus ("Senior Product Designer – Brand"). A headline the page can't back reads as keyword-stuffing. Job titles and dates in the history stay exactly as in the base.
- **Identity rules** in criteria.md (how to describe them, how never to) apply to the profile text too.
- **No hyperlinks** anywhere; contact details are plain text. File name `<First> <Last> CV.pdf`.
- **Confidentiality:** nothing from `forbidden_terms.txt`; no employer-internal names, ticket IDs or codenames.
  Public product names, open standards and common tools are fine.
- **Skills once:** every skill appears in exactly one Skills group, also inside parentheses ("caching (Redis)"
  plus "Redis" is a repeat). When tailoring adds or regroups a line, remove the moved items from their old group.
  Never call a repeat harmless: it's a FAIL in check_cv.py and review_cv.py.
- **Voice:** outcome-first, specific, no filler. Match the field: designers show process and impact, QA shows
  quality outcomes and automation, product people show decisions and results.
- **Checks:** check_cv.py must print OK (1 page, no links, no skill listed twice, no forbidden terms, not template,
  ATS text order).
  Look at the rendered page. Keyword gaps it lists are gaps, not instructions to add words.
- **Expert review:** every CV passes cv-review.md (review_cv.py plus the checklist) before it's saved as ready.
- **Quality gate:** no CV is handed over below the bar in `cv-rubric.md` (GATE PASS + cold read 12/14). The
  person's forbidden claims live in `DATA/cv_rules.json`; every number must trace to a `--facts` file.
