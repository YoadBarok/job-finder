"""Find skills that a CV lists more than once.

A skill listed twice ("Redis" under Distributed Systems and again under Cloud & Data) reads as
padding to a recruiter, so every check treats it as a hard failure. Shared by review_cv.py
(the CV JSON), check_cv.py (the PDF's SKILLS section) and any HTML/Doc generator.

Items are split on commas, semicolons, sentence ends and parentheses, so "caching (Redis)" yields
both "caching" and "redis". Labels ("Cloud & Data:") are dropped. Matching ignores case,
punctuation and spacing, and items are also split at connectors ("caching with Redis", "via Redis").
"""
import re
from collections import OrderedDict

_LEAD = re.compile(r"^(?:and|with|via|using|incl\.?|including|e\.g\.?|such as)\s+", re.I)
_HEADING = re.compile(r"^[A-Z][A-Z &/,'-]{2,40}$")


def _norm(item: str) -> str:
    item = _LEAD.sub("", item.strip())
    return re.sub(r"[^a-z0-9+#]+", " ", item.lower()).strip()


def skill_items(lines):
    """[(normalized, original)] for every skill in the given skills lines."""
    out = []
    for line in lines:
        line = str(line[-1] if isinstance(line, (list, tuple)) else line)
        # drop "Label:" at the start of a line or after a sentence end
        line = re.sub(r"(?:^|(?<=\.\s))\s*[^,;():.]{1,40}:\s", " ; ", line + " ")
        # "rollouts with Feature Flags", "caching via Redis": the tool after the connector counts too
        parts = re.split(r"[,;()]|\.(?=\s|$)|\s(?:and|with|via|using|on|in)\s", line)
        for p in parts:
            p = p.strip(" .")
            n = _norm(p)
            if n:
                out.append((n, p))
    return out


def duplicate_skills(lines):
    """Original spellings of skills that appear more than once, in first-seen order."""
    seen, dups = {}, OrderedDict()
    for n, orig in skill_items(lines):
        if n in seen:
            dups.setdefault(n, seen[n])
        else:
            seen[n] = orig
    return list(dups.values())


def skills_section(text: str):
    """Lines of the SKILLS section of extracted CV text (up to the next ALL-CAPS heading)."""
    out, on = [], False
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if _HEADING.match(line) and any(c.isalpha() for c in line):
            if on:
                break
            on = "SKILL" in line.upper()
            continue
        if on:
            out.append(line)
    # join wrapped lines: a line that doesn't start with "Label:" continues the previous one
    joined = []
    for line in out:
        if joined and not re.match(r"^[^,;():.]{1,40}:\s", line):
            joined[-1] += " " + line
        else:
            joined.append(line)
    return joined
