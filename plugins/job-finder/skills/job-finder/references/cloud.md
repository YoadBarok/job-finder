# Cloud mode: nothing on the person's computer

For people who use Claude on a phone, on the web, or on a computer they can't install things on. Everything runs
in Claude's own workspace, and the data lives in the person's Google Drive:

- **Job Finder/Data/**: dated snapshots `jobfinder-data-YYYY-MM-DD-HHMM.zip` of the files that change (criteria,
  answer bank, settings, base CV, `background/` notes, tracker, seen jobs). The newest one is the current state; older ones are backups.
- **Job Finder tracker** (Google Sheet): the Jobs tab, synced as in google.md.
- **Job Finder/CVs/<job folder>/**: each job's CV PDF (and notes.md / APPLY.md if useful on the phone).

Needs: the Google Drive and Google Sheets connectors, and code execution turned on (Settings > Capabilities).
Drive can't change a file after creating it, which is why the data is saved as a new snapshot each time.

## Start of every session
1. Find the newest snapshot: Drive `search_files` with `title contains 'jobfinder-data-' and mimeType =
   'application/zip'`, `orderBy: "modifiedTime desc"`, `pageSize: 1`. (google.json inside also has `dataFolderId`.)
2. `download_file_content` on it. The app saves the binary to a file and gives the path.
3. `python3 SCRIPTS/cloud_store.py unpack --src <that path> --data ~/jf --title <the snapshot's title>` (any empty folder in the workspace), then
   use `--data ~/jf` (or `export JOB_FINDER_DATA=~/jf`) for every script, exactly as with a local folder.
4. Sync the Jobs tab first (google.md): statuses changed on the phone come in.

## End of every session (and after each finished step in a long one)
1. Sync the Jobs tab (google.md), upload new CVs to Drive.
2. Look up the newest snapshot's title again (as at the start), then
   `python3 SCRIPTS/cloud_store.py pack --data ~/jf --out-dir ~/jf-out --newest <that title>`. It prints
   `fileReference`. It refuses when another session saved after this one started (a long phone chat is the usual
   case): download the newer snapshot, unpack it to another folder, carry this session's changes over (tracker
   rows via track.py, notes, criteria lines, CV files), and pack from there. Never upload over newer work.
   It also refuses when a data file is empty: rebuild it (tracker.csv from the Jobs tab) before saving.
3. Drive `create_file`: `title` from the output, `parentId` = the Data folder, `contentMimeType: "application/zip"`,
   `disableConversionToGoogleType: true`, `base64Content` = the `fileReference` (the app sends the file itself;
   the path must be under the home folder, not /tmp). Never type the zip's base64 by hand.
4. Say "Saved" in one line. If the upload fails, say so plainly: the changes are lost when the session ends.
Never trash old snapshots unless the person asks; they're small.

## Searching for jobs from the cloud
The workspace often can't reach the job boards (the doctor's network check fails). In order:
1. **Allowed websites:** ask once: claude.ai in a browser > Settings > Capabilities > Allowed websites, keep
   "Standard download sites only", and add: boards-api.greenhouse.io, api.ashbyhq.com, api.lever.co,
   apply.workable.com, *.recruitee.com, *.jobs.personio.de, www.arbeitnow.com, jobicy.com, remoteok.com,
   remotive.com (the doctor prints the same list). Then a **new chat**: a running chat keeps its old network.
   If the doctor's network check still fails there, the setting isn't honored on that plan yet: move on.
2. **Desktop app with the built-in browser** (any OS): the browser fallback in sourcing.md.
3. **Apify** (paid, within the approved budget): LinkedIn public search (sourcing.md).
4. **Web search and fetch** for a few named companies or a pasted job link.
Say which one was used and what it couldn't cover.

## Setup in cloud mode
Same interview as setup.md, with these differences: ask for the Allowed websites above at the start (it
needs a new chat to take effect, so the first search may be in the next chat); no folder step; their CV comes as a Drive link or an
attachment; create the Drive folders (Job Finder, Data, CVs) and the tracker sheet (google.md) at the start;
save a snapshot after each step of the interview, so nothing is lost if the chat ends early.
Tell them once, plainly: their preferences, answer bank, confidential-terms list and CVs are stored in their own
Google Drive, private to them.

## Moving from a local folder to cloud mode
Zip the folder's files (cloud_store.py pack --data <their folder>), upload as the first snapshot, upload job CVs
(google.md), and set `"storage": "cloud"` and `dataFolderId` in google.json before packing. Keep their local folder
until they've opened one cloud session successfully.
