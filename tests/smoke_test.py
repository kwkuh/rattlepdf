#!/usr/bin/env python3
"""End-to-end smoke & verification test suite for rattlepdf."""
import os
import subprocess
import sys
import tempfile


def make_sample_pdf(path: str, pages_text: list[str], author: str = "Alice Secret", with_js: bool = False):
    """Generates a valid, uncompressed multi-page PDF 1.7 file for testing."""
    objs = []
    # 1: Catalog, 2: Pages, 3: Info, 4: Font
    js_entry = " /OpenAction << /S /JavaScript /JS (app.alert('pwned')) >>" if with_js else ""
    objs.append(f"<< /Type /Catalog /Pages 2 0 R{js_entry} >>".encode())

    page_nums = []
    next_num = 5
    page_objs = []
    for text in pages_text:
        p_num = next_num
        c_num = next_num + 1
        next_num += 2
        page_nums.append(p_num)
        stream = f"BT /F1 14 Tf 72 720 Td ({text}) Tj ET".encode()
        page_body = (
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            f"/Resources << /Font << /F1 4 0 R >> >> /Contents {c_num} 0 R >>"
        ).encode()
        content_body = (
            f"<< /Length {len(stream)} >>\nstream\n".encode()
            + stream
            + b"\nendstream"
        )
        page_objs.append((p_num, page_body))
        page_objs.append((c_num, content_body))

    kids = " ".join(f"{n} 0 R" for n in page_nums)
    objs.append(f"<< /Type /Pages /Kids [ {kids} ] /Count {len(page_nums)} >>".encode())
    objs.append(f"<< /Title (Confidential Report) /Author ({author}) /Creator (TestSuite) >>".encode())
    objs.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")

    all_objs = [(1, objs[0]), (2, objs[1]), (3, objs[2]), (4, objs[3])] + page_objs
    out = bytearray(b"%PDF-1.7\n%\xe2\xe3\xcf\xd3\n")
    offsets = {}
    for num, body in all_objs:
        offsets[num] = len(out)
        out.extend(f"{num} 0 obj\n".encode())
        out.extend(body)
        out.extend(b"\nendobj\n")

    xref_off = len(out)
    max_num = max(offsets)
    out.extend(f"xref\n0 {max_num + 1}\n0000000000 65535 f \n".encode())
    for i in range(1, max_num + 1):
        out.extend(f"{offsets[i]:010d} 00000 n \n".encode())
    out.extend(
        f"trailer\n<< /Size {max_num + 1} /Root 1 0 R /Info 3 0 R >>\nstartxref\n{xref_off}\n%%EOF\n".encode()
    )
    with open(path, "wb") as f:
        f.write(out)


def run(cmd: list[str]) -> str:
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        print(f"FAIL: {' '.join(cmd)}\nSTDOUT: {res.stdout}\nSTDERR: {res.stderr}", file=sys.stderr)
        sys.exit(1)
    return res.stdout


def main():
    if len(sys.argv) < 2:
        print("usage: smoke_test.py <path-to-rattlepdf>")
        sys.exit(2)
    bin_path = sys.argv[1]

    with tempfile.TemporaryDirectory() as td:
        p1 = os.path.join(td, "doc1.pdf")
        p2 = os.path.join(td, "doc2.pdf")
        make_sample_pdf(p1, ["Page 1 SECRET-NIK-998877", "Page 2 Public Data"], author="John Confidential", with_js=True)
        make_sample_pdf(p2, ["Doc2 Page A"])

        # 1. Inspect
        info = run([bin_path, "info", p1])
        assert "Pages:           2" in info, info
        assert "/JavaScript" in info and "/OpenAction" in info, info
        print("OK inspect")

        # 2. Verified Redact
        redacted = os.path.join(td, "redacted.pdf")
        rec = run([bin_path, "redact", p1, redacted, "SECRET-NIK-998877", "John Confidential"])
        assert "0 (PROVED)" in rec, rec
        orig_bytes = open(p1, "rb").read()
        red_bytes = open(redacted, "rb").read()
        assert len(orig_bytes) == len(red_bytes), "Byte length changed!"
        assert b"SECRET-NIK-998877" not in red_bytes
        assert b"John Confidential" not in red_bytes
        print("OK verified redact")

        # 3. Verified Sanitize
        sanitized = os.path.join(td, "sanitized.pdf")
        run([bin_path, "sanitize", p1, sanitized])
        san_bytes = open(sanitized, "rb").read()
        for tok in (b"/JavaScript", b"/JS", b"/OpenAction", b"/Author"):
            assert tok not in san_bytes, f"Token {tok} still present!"
        info_san = run([bin_path, "info", sanitized])
        assert "CLEAN" in info_san, info_san
        print("OK verified sanitize")

        # 4. Merge
        merged = os.path.join(td, "merged.pdf")
        run([bin_path, "merge", merged, p1, p2])
        info_m = run([bin_path, "info", merged])
        assert "Pages:           3" in info_m, info_m
        print("OK merge (2 + 1 = 3 pages)")

        # 5. Split
        split_out = os.path.join(td, "split.pdf")
        run([bin_path, "split", merged, "1,3", split_out])
        info_s = run([bin_path, "info", split_out])
        assert "Pages:           2" in info_s, info_s
        print("OK split (extracted 2 of 3 pages)")

        # 6. Rotate
        rot_out = os.path.join(td, "rotated.pdf")
        run([bin_path, "rotate", p2, "90", rot_out])
        rot_bytes = open(rot_out, "rb").read()
        assert b"/Rotate 90" in rot_bytes
        rot2_out = os.path.join(td, "rotated2.pdf")
        run([bin_path, "rotate", rot_out, "270", rot2_out])
        assert b"/Rotate 0" in open(rot2_out, "rb").read()
        print("OK rotate (90 + 270 -> 0 deg)")

    print("ALL RATTLEPDF SMOKE TESTS PASSED!")


if __name__ == "__main__":
    main()
