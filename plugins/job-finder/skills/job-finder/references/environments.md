# Working in different places

## Claude Code (terminal or Code tab)
Scripts run locally. Use `python3 SCRIPTS/doctor.py --json` at the start. If the data folder is outside the
project, ask the person to type `/add-dir <path>` once (or configure.py `--claude-settings .claude/settings.local.json`).

## Claude app with a connected folder (chat or Cowork)
- The person's files stay in the connected folder on their computer. If your file tools can open that folder
  directly, work there. If you only reach it by copying files (stage in, commit out), copy in only what a step
  needs (criteria.md, search.json, base/cv.base.json, apply_profile.json, the job's files), run the scripts in
  your workspace with `--data <your local copy>`, and copy results back into `jobs/<folder>/`, `tracker.csv`,
  `seen.json` and `candidates/`.
- Never open other folders on their computer.
- Scripts need Python 3 and Node with the `docx` library; LibreOffice for PDFs. If something's missing in your
  workspace, use your own document tools to produce the same .docx and .pdf, following cv-rules.md.
- If your workspace can't reach the job-board feeds, use web fetch on the same URLs.

## No folder at all (phone, web, or a computer without the desktop app)
Use cloud mode (cloud.md): the data lives in their Google Drive and everything runs in your workspace. Without
the Google Drive connector, suggest it; until it's on, you can still review a pasted job description against a CV
they attach, but don't run setup.
