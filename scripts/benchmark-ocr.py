#!/usr/bin/env python3
"""Verify page-targeted extraction and OCR against a generated PDF."""
import json
from pathlib import Path
import statistics
import subprocess
import tempfile
import time
import zlib

text = "Operating voltage 3.3 V. Maximum current 120 mA."
stream = f"BT /F1 16 Tf 72 680 Td ({text}) Tj ET".encode()
objects = [
    b"<< /Type /Catalog /Pages 2 0 R >>",
    b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
    b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
    b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream",
]
def build_pdf(objects):
    pdf = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for index, obj in enumerate(objects, 1):
        offsets.append(len(pdf))
        pdf.extend(f"{index} 0 obj\n".encode() + obj + b"\nendobj\n")
    xref = len(pdf)
    pdf.extend(f"xref\n0 {len(offsets)}\n0000000000 65535 f \n".encode())
    for offset in offsets[1:]:
        pdf.extend(f"{offset:010d} 00000 n \n".encode())
    pdf.extend(f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode())
    return pdf

with tempfile.TemporaryDirectory(prefix="codex-ocr-test-") as temp:
    path = Path(temp) / "datasheet.pdf"
    path.write_bytes(build_pdf(objects))
    command = [str(Path(__file__).resolve().with_name("codex-pdf.py")), str(path), "1"]
    for name, extra in [("text layer", []), ("forced page OCR", ["--ocr"])]:
        durations = []
        for _ in range(3):
            start = time.monotonic()
            result = subprocess.run(command + extra, check=True, capture_output=True, text=True)
            durations.append((time.monotonic() - start) * 1000)
            assert result.stdout.strip() == text, repr(result.stdout)
        print(json.dumps({"variant": name, "median_ms": round(statistics.median(durations), 2), "exact_match": True}))

    # Embed a raster page with no text layer, then verify automatic fallback.
    raster = Path(temp) / "raster"
    subprocess.run(["pdftoppm", "-r", "150", "-gray", "-singlefile", str(path), str(raster)], check=True)
    data = raster.with_suffix(".pgm").read_bytes()
    magic, dimensions, max_value, pixels = data.split(b"\n", 3)
    assert magic == b"P5" and max_value == b"255"
    width, height = dimensions.split()
    compressed = zlib.compress(pixels)
    draw = b"q 612 0 0 792 0 0 cm /Im0 Do Q"
    scanned = Path(temp) / "scanned.pdf"
    scanned.write_bytes(build_pdf([
        objects[0], objects[1],
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /XObject << /Im0 4 0 R >> >> /Contents 5 0 R >>",
        b"<< /Type /XObject /Subtype /Image /Width " + width + b" /Height " + height +
        b" /ColorSpace /DeviceGray /BitsPerComponent 8 /Filter /FlateDecode /Length " +
        str(len(compressed)).encode() + b" >>\nstream\n" + compressed + b"\nendstream",
        b"<< /Length " + str(len(draw)).encode() + b" >>\nstream\n" + draw + b"\nendstream",
    ]))
    start = time.monotonic()
    result = subprocess.run([command[0], str(scanned), "1"], check=True, capture_output=True, text=True)
    assert result.stdout.strip() == text and "OCR output" in result.stderr
    print(json.dumps({"variant": "image-only page automatic OCR", "ms": round((time.monotonic() - start) * 1000, 2), "exact_match": True}))
