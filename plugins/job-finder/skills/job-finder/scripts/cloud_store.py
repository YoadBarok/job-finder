#!/usr/bin/env python3
"""Cloud mode: the data folder lives in the person's Google Drive as dated snapshots, so Job Finder runs with nothing
on their computer (phone, web, any OS). See references/cloud.md.

Drive can't change a file after creating it, so each session ends by uploading a new snapshot (a small zip of the
files that change: criteria, answer bank, settings, base CV, tracker, seen jobs) to "Job Finder/Data", and the
next session starts from the newest one. Older snapshots are a free backup history.

  cloud_store.py unpack --src <downloaded .zip> --data <empty work dir> --title <its title in Drive>
  cloud_store.py pack   --data <work dir> [--out-dir DIR]     # prints the zip's path, sha256 and Drive title

CVs and job folders go to Drive as their own files (references/google.md); the tracker is also the Jobs tab.
"""
import argparse, base64, datetime as dt, hashlib, io, json, os, re, sys, zipfile
from pathlib import Path

FILES = ["criteria.md", "search.json", "companies.json", "apply_profile.json", "answers.md", "forbidden_terms.txt",
         "tracker.csv", "seen.json", "board_state.json", "feeds_state.json", "google.json", "sheet_state.json",
         "apify-runs.csv"]
DIRS = ["base", "background"]  # the approved base CV; background notes (role summaries: context only, never quoted)
RECENT = {"candidates": 7}  # search results: keep the last N days (files are named YYYY-MM-DD...)
MAX_BYTES = 5_000_000    # a snapshot is normally well under 1 MB


def zip_bytes(src: Path) -> bytes:
    """The snapshot from a .zip file, or from a tool result that holds it as base64 (download_file_content)."""
    raw = src.read_bytes()
    if raw[:2] == b"PK":
        return raw
    text = raw.decode("utf-8", "ignore")
    runs = re.findall(r"[A-Za-z0-9+/=]{200,}", text.replace("\\n", "").replace("\\/", "/"))
    for run in sorted(runs, key=len, reverse=True):
        try:
            b = base64.b64decode(run + "=" * (-len(run) % 4))
        except ValueError:
            continue
        if b[:2] == b"PK":
            return b
    sys.exit("no zip snapshot found in that file")


def safe_members(z: zipfile.ZipFile):
    for m in z.infolist():
        name = m.filename
        if name.endswith("/") or name.startswith(("/", "\\")) or ".." in Path(name).parts or m.file_size > MAX_BYTES:
            continue
        if name in FILES or any(name.startswith(d + "/") for d in list(DIRS) + list(RECENT)):
            yield m


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["pack", "unpack"])
    ap.add_argument("--data", required=True)
    ap.add_argument("--src")
    ap.add_argument("--out-dir")
    ap.add_argument("--title", help="unpack: the snapshot's title in Drive (so pack can tell if a newer one appears)")
    ap.add_argument("--newest", help="title of the newest snapshot in Drive right now (pack refuses if it isn't the "
                                     "one this session started from)")
    a = ap.parse_args()
    d = Path(a.data).expanduser()
    os.umask(0o077)

    if a.cmd == "unpack":
        if not a.src:
            sys.exit("unpack needs --src")
        z = zipfile.ZipFile(io.BytesIO(zip_bytes(Path(a.src))))
        got = []
        for m in safe_members(z):
            p = d / m.filename
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(z.read(m))
            got.append(m.filename)
        for sub in ("jobs", "candidates", "base"):
            (d / sub).mkdir(parents=True, exist_ok=True)
        meta = json.loads(z.read("snapshot.json")) if "snapshot.json" in z.namelist() else {}
        (d / ".snapshot").write_text(json.dumps({"loaded": a.title or meta.get("title") or "",
                                                 "created": meta.get("created")}))
        print(json.dumps({"dataDir": str(d), "files": sorted(got), "created": meta.get("created")}, indent=1))
        return

    empty = [f for f in FILES if (d / f).is_file() and (d / f).stat().st_size == 0]
    if empty:
        sys.exit(f"refusing to save: {', '.join(empty)} is empty (a failed write?). Restore it from the sheet or an "
                 "older snapshot first.")
    based = json.loads((d / ".snapshot").read_text()) if (d / ".snapshot").exists() else {}
    if a.newest and based.get("loaded", "").startswith("jobfinder-data-") and a.newest != based["loaded"]:
        sys.exit(f"refusing to save: this session started from {based['loaded']}, but {a.newest} is newer (another "
                 "session saved meanwhile). Download it, unpack it to a new folder, merge both sets of changes "
                 "(cloud.md), then save.")
    now = dt.datetime.now()
    out_dir = Path(a.out_dir) if a.out_dir else d.parent
    out_dir.mkdir(parents=True, exist_ok=True)
    title = f"jobfinder-data-{now:%Y-%m-%d-%H%M}.zip"
    out = out_dir / title
    names = []
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for f in FILES:
            if (d / f).is_file():
                z.write(d / f, f); names.append(f)
        cutoff = (now - dt.timedelta(days=max(RECENT.values()))).strftime("%Y-%m-%d")
        for sub in list(DIRS) + list(RECENT):
            for p in sorted((d / sub).rglob("*")):
                if sub in RECENT and p.name[:10] < cutoff:
                    continue
                if p.is_file() and p.stat().st_size <= MAX_BYTES:
                    rel = p.relative_to(d).as_posix(); z.write(p, rel); names.append(rel)
        z.writestr("snapshot.json", json.dumps({"created": now.isoformat(timespec="minutes"), "title": title,
                                                "basedOn": based.get("loaded"), "files": names}))
    sha = hashlib.sha256(out.read_bytes()).hexdigest()
    print(json.dumps({"path": str(out.resolve()), "title": title, "bytes": out.stat().st_size, "sha256": sha,
                      "fileReference": f"sha256:{sha}:{out.resolve().as_posix()}", "files": len(names)}, indent=1))


if __name__ == "__main__":
    main()
