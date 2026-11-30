#!/usr/bin/env python3
"""Convert a CV .docx to .pdf next to it, owner-only permissions.

  python3 scripts/to_pdf.py "<job folder>/<Name> CV.docx"
"""
import os, subprocess, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from jf_config import soffice_path  # noqa: E402


def main():
    os.umask(0o077)
    src = Path(sys.argv[1]).expanduser().resolve()
    soffice = soffice_path()
    if not soffice:
        sys.exit("LibreOffice not found. Install it (macOS: brew install --cask libreoffice; "
                 "Windows: winget install TheDocumentFoundation.LibreOffice), then try again.")
    subprocess.run([soffice, "--headless", "--convert-to", "pdf", "--outdir", str(src.parent), str(src)],
                   check=True, capture_output=True)
    out = src.with_suffix(".pdf")
    os.chmod(out, 0o600)
    print(out)


if __name__ == "__main__":
    main()
