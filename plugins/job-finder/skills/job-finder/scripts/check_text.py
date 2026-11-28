#!/usr/bin/env python3
"""Check any drafted text (form answers, cover notes, answers.md) for confidential terms before the person sees it.

    python3 check_text.py --data <DATA> <file> [<file> ...]      or      ... --data <DATA> -   (stdin)

Uses <DATA>/forbidden_terms.txt (the same list check_cv.py uses), matching whole words, case-insensitive.
Prints OK, or every term found with its line, and exits 1.
"""
import argparse, re, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from jf_config import data_dir  # noqa: E402


def terms(data: Path) -> list[str]:
    p = data / "forbidden_terms.txt"
    if not p.exists():
        return []
    return [w.strip() for w in p.read_text().splitlines() if w.strip() and not w.strip().startswith("#")]


def find(text: str, words: list[str]) -> list[tuple[str, int, str]]:
    hits = []
    for w in words:
        rx = re.compile(r"(?<![A-Za-z0-9])" + re.escape(w) + r"(?![A-Za-z0-9])", re.I)
        for n, line in enumerate(text.splitlines(), 1):
            if rx.search(line):
                hits.append((w, n, line.strip()[:120]))
    return hits


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=None)
    ap.add_argument("files", nargs="+")
    a = ap.parse_args()
    words = terms(data_dir(a.data))
    bad = 0
    for f in a.files:
        text = sys.stdin.read() if f == "-" else Path(f).read_text()
        for w, n, line in find(text, words):
            print(f"CONFIDENTIAL  {f}:{n}  '{w}'  {line}")
            bad += 1
    print("OK" if not bad else f"{bad} confidential term(s) found: rephrase before showing or sending")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
