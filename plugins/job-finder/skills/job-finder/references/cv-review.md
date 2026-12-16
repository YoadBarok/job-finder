# CV review: the expert pass every CV gets before it's saved

Act as a senior recruiter and CV writer for the person's field: you have read thousands of CVs, you know how
applicant tracking systems (ATS) parse and rank them, and you know what hiring managers look for. The bar: a
recruiter skimming for 7 seconds wants to interview this person, and an ATS ranks it near the top for the job.
Truth outranks everything below: never fix a CV by adding something the person didn't do.

## When
- **Every tailored CV**, after check_cv.py prints OK and **before** the CV is tracked, uploaded or shown as ready.
- **The base CV at setup** (setup.md step 3), and whenever the person asks "review my CV" (the `review` skill).
  For the base CV, propose changes and apply only the ones they approve: it's their document.

## Steps
1. `python3 SCRIPTS/review_cv.py <cv.json> --pdf "<Name> CV.pdf" [--jd <posting.txt>] --gate --facts
   DATA/base/cv.base.json DATA/criteria.md [other fact files]` (the gate in `cv-rubric.md`). Save the posting
   text to the job folder as `posting.txt` and pass it. FAIL or GATE BLOCKED blocks saving.
2. Look at the rendered page (pdftoppm, then view the image): what a human sees in the first 7 seconds.
3. Go through the checklist below. Write the result in notes.md under `## CV review`: score, verdict, what you
   fixed, what's left and why.
4. **Fix what needs no new facts** (wording, order, cutting, headline within cv-rules.md, keywords they truly
   have), rebuild, re-run check_cv.py and review_cv.py. At most three rounds.
5. **Needs a fact you don't have** (a number, scale, team size, outcome): ask the person, in one short list,
   and record answers in Confirmed facts. Never estimate a number, never write "~X%" unless they gave it.
6. **Verdict:** `ready` only when the gate prints GATE PASS, the cold read in `cv-rubric.md` scores 10+ of 12
   with no 0, there's no open WARN you could fix, and the checklist has no "no".
   Otherwise `needs your input` with the questions. Only a `ready` CV (or one the person explicitly accepts as
   is) is tracked as cv-ready, uploaded to Drive or put in an apply kit.

## The checklist (answer each yes/no for yourself; fix every no you can)

**1. It parses (ATS)**
- Single column, standard section headings (Profile/Summary, Experience, Skills, Education), no tables, text
  boxes, icons, images, or contact details in a header/footer. The extracted text reads in the right order:
  name, then contact, then the rest.
- Dates as "Mon YYYY – Mon YYYY" everywhere; job title and company on one line; reverse chronological.
- Exact wording from the posting for skills they have (ATS matching is literal: "Kubernetes" not only "K8s";
  write both the acronym and the full name once for key terms, e.g. "Role-Based Access Control (RBAC)").
- File name `<First> <Last> CV.pdf`; a real text PDF (not a scan); fonts embedded.

**2. The 7-second scan (top third of the page)**
- Name, then a headline that names the role they're applying for, if it's true of them (cv-rules.md). One title,
  not three.
- Profile: 2-3 lines, 40-60 words: who they are, their strongest 2 themes for *this* job, one concrete anchor
  (years, scale or a result). No adjectives about themselves ("passionate", "results-driven").
- The most relevant role and its strongest bullet are visible without scrolling.

**3. Every bullet earns its line**
- Starts with a strong, specific past-tense verb (present tense only for the current role, consistently).
- Shows impact, not duty: what changed, for whom, how much ("Cut form load time from 12 s to under 1 s by ...").
  The shape: result + how + scope. Duties ("responsible for") and activities without a result get rewritten.
- About half or more have a real number (users, engineers, %, time, money, volume, team size). Missing ones are
  questions for the person.
- Ownership words match the truth: led / owned / designed / built / shipped / contributed (cv-rules.md
  "designed vs built vs released"). No inflation: an expert reviewer distrusts "pioneered", "spearheaded",
  "revolutionized" unless the bullet proves it.
- 1-2 lines each; no bullet repeats another; 3-6 bullets for recent roles, 1-2 for old or unrelated ones.
- Tools in the bullet where they mattered; the skills list isn't the only place they appear.

**4. Fit for this job**
- The posting's top 5 requirements: each is evidenced by a bullet or skill, or listed as a gap in notes.
- Order serves the job: the most relevant bullets first within each role; irrelevant detail cut to make room.
- Seniority signals match the level: scope, ownership, cross-team work, mentoring, decisions and trade-offs.
- Nothing that hurts: an unrelated old role takes one line; no jargon only their old employer understands.

**5. Clean**
- No pronouns, no filler words, no vague intensifiers ("significantly") where a number could go.
- One spelling convention (UK or US), one date style, one bullet style, consistent punctuation and capitals.
- Skills: grouped, each skill exactly once (review_cv.py and check_cv.py FAIL on a repeat, also inside
  parentheses), no soft skills, nothing they couldn't discuss in an interview.
- Contact: email, phone, city/country, LinkedIn as plain text. No photo, age, birth date, marital status or full
  address unless their region expects it (DACH sometimes expects a photo: ask).
- Fits the page it was meant to (one page if the base is one page) without shrinking text.

**6. Safe**
- Every claim traces to the base CV, Confirmed facts or background files (a fresh reviewer agent helps).
- No forbidden or employer-internal terms (check_cv.py), no confidential numbers.
- Nothing they'd struggle to explain in an interview.

## Field notes
- **Engineers:** systems, scale (requests, data, users), reliability, performance numbers, architecture
  decisions; link to public work as plain text (GitHub).
- **Designers:** process and outcomes (conversion, task success, adoption), a portfolio URL near the top.
- **QA:** coverage, escaped defects, automation share, release speed.
- **Product people:** decisions, metrics moved, scope (teams, revenue), discovery-to-launch stories.
- **Career changers:** a profile that names the transition; transferable bullets reworded for the new field.
