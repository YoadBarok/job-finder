---
name: review
description: Reviews a CV like a senior recruiter and ATS expert - parsing, the 7-second scan, bullet impact, job fit and polish - then fixes what it can and asks for missing facts. Use for "review my CV", "is my CV good", "check this CV against the job", or after any CV is built.
---
Use the `job-finder` skill's CV review: read `references/cv-review.md` and follow it. Run
`scripts/review_cv.py --gate --facts ...` on the CV's JSON (and its PDF, and the job posting if there is one), score
the cold read in `references/cv-rubric.md`, look at the rendered page, then go through the checklist. Fix only what needs no new facts; ask the person for the rest. For their
base CV, propose changes and apply only the ones they approve. Never add anything that isn't true.
If the CV isn't in Job Finder's format yet (a PDF or Word file they attached), rebuild it word for word as JSON
first (setup.md step 3), then review it.
