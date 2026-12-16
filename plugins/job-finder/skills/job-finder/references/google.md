# Google Sheets and Drive mode (optional)

For people who want to track and apply from their phone. The tracker shows up as a Google Sheet (status, apply
link, CV link, notes) and each job's CV PDF goes into a Drive folder. The data folder stays the working copy:
criteria.md, answers.md, forbidden_terms.txt, the base CV and the job folders never leave it. Only the tracker
rows and the CV PDFs go to Google.

Needs the **Google Sheets** and **Google Drive** connectors in Claude. If they aren't connected, suggest them
(SearchMcpRegistry → SuggestConnectors) and keep using the local tracker until they are. Everything here is
done by Claude with the connectors; `scripts/sheet_sync.py` decides what to write.

## Setup (setup.md step 1 offers it)
Ask: *"Where do you want to manage your search: in a folder on this computer, or also in Google Sheets and
Drive (see and update it from your phone)? With Google, your job list and the CVs I make are saved in your
own Google Drive, private to you."* If they pick Google:

1. Drive `create_file`: a folder "Job Finder" (`application/vnd.google-apps.folder`), a sheet "Job Finder
   tracker" (`application/vnd.google-apps.spreadsheet`, `parentId` = the folder) and a subfolder "CVs".
   If they already have a sheet they want to use, take its link instead (the ID is the part after `/d/`).
2. `sheet_sync.py init --data <DATA> --spreadsheet-id <ID> --url <sheet URL> --folder-id <CVs ID> --folder-url <URL>`
3. `sheet_sync.py format --data <DATA> --sheet-id 0` → send its `requests` with `update_spreadsheet`
   (tab named "Jobs", bold frozen header, a status dropdown, status colors: green for applied, interviewing
   and offer, blue for cv-ready, red for rejected; column widths).
4. First sync (below). Give them the sheet link and suggest the Google Sheets app on their phone.

**Base CV from Drive:** in this mode they can paste a Drive link to their current CV instead of attaching it.
Take the file ID from the link, read it with Drive `read_file_content` (Google Doc, PDF or Word all work),
and rebuild it word for word as usual (setup.md step 3). Keep a copy as `base/base.pdf`: for a Google Doc,
`download_file_content` with `exportMimeType: "application/pdf"`; for a PDF, `download_file_content` and decode.
Never edit or move their original in Drive.

## Sync (every session that touches the tracker, and at the end of each round)
1. `get_values` with range `'Jobs'!A:Z`; save the result to a file (large results are saved for you).
2. `sheet_sync.py merge --data <DATA> --sheet <file>`. It updates tracker.csv and writes `sheet_write.json`
   (`range` + `values`). Report what came from the sheet (e.g. "you marked Acme applied") in one line.
3. `update_values` with exactly that range and those values. When only one column changed (e.g. CV links), it's
   safer to write just that column (e.g. `'Jobs'!E2:E<n>`, `null` for rows to leave alone). Do steps 1-3 back to back: an edit the person
   makes between the read and the write is overwritten.
4. `get_values` again, save it, `sheet_sync.py confirm --data <DATA> --sheet <file>`. If it fails, sync again.

Columns: Status, Company, Role, **Apply** and **CV** (short clickable labels), Score, Found, Updated, Source, Note,
and **Job URL** last (the full link, narrow and clipped). A 1.6.0 sheet with URLs in "Apply link" is migrated on the
next merge (written from A1; write only the changed columns D, E and K if nothing else changed).

Rules the merge applies: matched by the Job URL (or a URL pasted under Apply in a new row); a cell only the person changed wins, a cell only Claude changed
wins, and when both changed the person wins (reported as a conflict). An unknown status they typed is reported,
not taken. Rows they add by hand are tracked (source "pasted"); rows they delete are never added back. Columns
they add or move are left alone. Values are written as text (a leading apostrophe) so dates and titles don't
turn into numbers or formulas; the score stays a number.

Always change statuses with track.py first and then sync; never write the tracker or the sheet by hand.

## CVs in Drive
After building and checking a job's CV PDF (check_cv.py passed; if the CV was made another way, such as a Google
Doc built from HTML, export its PDF and run check_cv.py on that before anything is uploaded or shown), upload it with Drive `create_file`:
`title` = the file name (`<First> <Last> CV.pdf`, the same for every job; the company goes in the folder name), `parentId` = a subfolder per job named "<Company> - <Role>" (create it in the CVs folder),
`contentMimeType: "application/pdf"`, `disableConversionToGoogleType: true`, `base64Content` = the PDF in
base64 (where the app accepts a file reference, `sha256:<hash>:<absolute path>`, use that instead of typing base64). Then `sheet_sync.py set-cv --data <DATA> --link <job URL> --url <the file's webViewLink>` and sync.
If the upload fails (large files can), say so and leave the CV cell empty; the local PDF is still there.
Never share, move or trash files in their Drive, and never upload criteria.md, answers.md, notes with
confidential context, or anything from their other folders.

## Turning it off
Delete google.json from the data folder (ask first). The sheet and the Drive files stay theirs.
