# RattlePDF

**100% offline PDF Swiss-Army knife compiled into a single native binary with Anthropic's [Rattle](https://github.com/anthropics/rattle) language and machine-checked [AnTT](https://github.com/anthropics/rattle/tree/main/antt) formal proofs.**

**Live browser preview (100% client-side, zero upload):** [rattle.a-i.sh/pdf](https://rattle.a-i.sh/pdf) · **Rattle Ecosystem Directory:** [rattle.a-i.sh](https://rattle.a-i.sh)

No cloud uploads. No Electron. No Adobe subscription. No C/C++ parser CVEs.

---

## Why RattlePDF?

Online PDF tools require uploading sensitive files (IDs, contracts, bank statements) to someone else's server, and traditional PDF tools rely on huge C/C++ libraries with decades of memory-corruption CVEs. Worse, many "PDF redaction" tools only draw a black box on top of text while leaving the original bytes readable underneath.

**RattlePDF** ships as **one self-contained 459 KB static-pie Linux x86-64 binary** (zero external shared libraries, zero glibc) containing both a fast CLI and an embedded local Web UI (`http://127.0.0.1:7070`). Its security-critical core (`crates/pdf_core`) is written in pure Rattle (`.rt`) with formal specifications and machine-checked AnTT proofs:

| Core Function | Machine-Checked AnTT Theorem (`crates/pdf_core`) | Why It Matters |
|---|---|---|
| `redact_bytes` | `length result == length buf` and `forall idx, !matches_at(result, idx, secret)` | Mathematically guarantees **zero occurrences** of your secret remain anywhere in the output bytes while keeping PDF `xref` offsets valid |
| `pick_safe_mask` | `Some m -> forall k, needle[k] != m` | Picks a mask byte proved absent from the secret so single-pass redaction can never accidentally form a new match |
| `neutralize_pdf_key` | `length result == length buf` and `forall idx, !matches_at(result, idx, token)` | Neutralizes active PDF exploit triggers (`/JavaScript`, `/JS`, `/OpenAction`, `/Launch`, `/AA`, `/RichMedia`) into inert same-length PDF names |
| `compose_rotation` | `result < 360` and `result % 90 == 0` | Lossless page rotation algebra guaranteed within `{0, 90, 180, 270}` without integer overflow |
| `filter_valid_pages` | `result == valid_pages(total, requested)` (`1 <= p <= total`) | Out-of-bounds page ranges from untrusted user input can never panic or index past the document |
| `checked_total_pages` | `Some total -> total == a + b` | Overflow-safe page count accumulation during multi-PDF merges |
| `is_pdf_header` & `find_pattern` | Exact equivalence to formal byte-list specifications | Bounds-free, memory-safe header and trigger scanning |

---

## Features (v0.1.0)

- **Verified Byte-Level Redaction (`redact`)**: Erases sensitive strings directly from PDF bytes and prints a verification receipt.
- **Sanitize & Strip Metadata (`sanitize`)**: Neutralizes `/JavaScript`, `/JS`, `/OpenAction`, `/Launch`, `/AA`, `/RichMedia` and scrubs `/Author`, `/Creator`, `/Producer`, `/Title`, `/Subject`, `/Keywords`.
- **Inspect & Security Audit (`info`)**: Reports PDF version, file size, indirect object count, page count, FlateDecode streams, metadata, and active script/action warnings.
- **Merge PDFs (`merge`)**: Combines multiple PDFs with clean object renumbering, reference remapping, page-tree consolidation, and rebuilt `xref` tables.
- **Split / Extract Pages (`split`)**: Extracts selected pages or ranges (e.g. `1-3,5,8-10`) along with their transitive object dependencies.
- **Rotate Pages (`rotate`)**: Rotates all or selected pages by 90, 180, or 270 degrees losslessly.
- **Embedded Offline Web UI (`serve`)**: Drag-and-drop browser interface served locally on `127.0.0.1:7070` from inside the binary itself.

---

## Quick Start

### 1. Offline Web UI (Default)

```bash
./rattlepdf
# Opens local server at http://127.0.0.1:7070
# Custom port:
./rattlepdf serve --port 8080
```

### 2. CLI Usage

```bash
# Inspect structure, metadata, and active security triggers
rattlepdf info report.pdf

# Verified byte-level redaction (zero copies remain in output bytes)
rattlepdf redact contract.pdf contract-redacted.pdf "John Doe" "1234-5678-9012"

# Neutralize JavaScript/OpenAction triggers and strip metadata
rattlepdf sanitize untrusted.pdf clean.pdf

# Merge multiple PDFs
rattlepdf merge combined.pdf part1.pdf part2.pdf part3.pdf

# Extract specific pages
rattlepdf split combined.pdf 1-3,5 excerpt.pdf

# Rotate pages (all pages or specific range)
rattlepdf rotate scan.pdf 90 scan-fixed.pdf
rattlepdf rotate scan.pdf 180 scan-fixed.pdf 2,4-6
```

---

## Building & Verifying Proofs from Source

Requires **Linux x86-64**, **Bazel 9.3.1**, and the **Rattle 0.2.0** toolchain (via [`rattle-tools/rattle-toolchain`](https://github.com/rattle-tools/rattle-toolchain) or a local checkout of [`anthropics/rattle`](https://github.com/anthropics/rattle)).

```bash
# 1. Verify all AnTT formal proofs in pdf_core (zero axioms, zero proved=False)
bazel build //crates/pdf_core:pdf_core

# 2. Build the single optimized static binary (CLI + embedded Web UI)
bazel build //:rattlepdf

# 3. Run end-to-end tests on real multi-page PDFs
python3 tests/smoke_test.py ./bazel-bin/rattlepdf
```

---

## Architecture

```text
rattlepdf/
├── crates/pdf_core/           # Pure Rattle (.rt) formally verified core
│   ├── src/lib.rt             # Verified redaction, sanitizer, rotation, bounds, header
│   ├── specs/Lib.antt         # Formal AnTT specifications
│   └── proofs/                # Machine-checked invariants & proofs (0 axioms, 0 holes)
├── src/
│   ├── main.rt                # CLI entrypoint & local HTTP server
│   ├── pdf_ops.rt             # Indirect object parser, merge, split, rotate, inspect
│   ├── http.rt                # Minimal zero-dependency HTTP/1.1 handler
│   └── assets/index.html      # Embedded offline Web UI (compiled in via include_str!)
└── tests/smoke_test.py        # End-to-end test suite on real PDF 1.7 files
```

---

## Honest Limitations (v0.1.0)

- **Compressed streams (`/FlateDecode`)**: `redact` currently operates on uncompressed PDF streams, strings, and metadata, and explicitly warns in the verification receipt if `/FlateDecode` streams are present. Pure-Rattle verified Flate/zlib stream inflation is planned for v0.2.0.
- **Encrypted / password-protected PDFs** and **PDF 1.5+ compressed object streams (`/ObjStm`)** are not yet decoded in v0.1.0.
- **Target platform**: Linux x86-64 (matching upstream `anthropics/rattle` 0.2.0).
- **Research preview notice**: Rattle and AnTT themselves are research previews from Anthropic and have not undergone an independent security audit.

---

## License

Apache License 2.0. See [LICENSE](LICENSE).
