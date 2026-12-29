#!/usr/bin/env python3
"""Extract one PDF page, using OCR only for missing text or on request."""
import argparse
from pathlib import Path
import subprocess
import shutil
import sys
import tempfile


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path)
    parser.add_argument("page", type=int)
    parser.add_argument("--ocr", action="store_true", help="OCR even if the page contains a text layer.")
    args = parser.parse_args()
    if args.page < 1:
        parser.error("page must be positive")
    pdf = str(args.pdf.resolve(strict=True))
    page = str(args.page)
    if not args.ocr:
        result = subprocess.run(["pdftotext", "-f", page, "-l", page, "-layout", pdf, "-"],
                                check=True, stdout=subprocess.PIPE)
        if result.stdout.strip():
            sys.stdout.buffer.write(result.stdout)
            return
    if shutil.which("tesseract") is None:
        raise SystemExit('OCR requires Tesseract. Enter nix shell "path:$HOME/Projects/codex-workstation#tesseract-eng".')
    with tempfile.TemporaryDirectory(prefix="codex-pdf-") as temp:
        output = str(Path(temp) / "page")
        subprocess.run(["pdftoppm", "-f", page, "-l", page, "-r", "300",
                        "-gray", "-png", "-singlefile", pdf, output], check=True)
        print("OCR output; verify numbers and units against the original page.", file=sys.stderr)
        subprocess.run(["tesseract", output + ".png", "stdout", "-l", "eng"], check=True)


if __name__ == "__main__":
    main()
