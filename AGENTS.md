# RattlePDF Project Guidelines

- `crates/pdf_core` is pure Rattle (`.rt`) with AnTT specs (`specs/Lib.antt`) and machine-checked proofs (`proofs/Lib.antt`, `proofs/Invariants.antt`). Never weaken contracts or add `proved = False`, `unproved`, or `axioms` to `crates/pdf_core`.
- `src/` contains the single-binary CLI, PDF structure operations, and zero-dependency offline HTTP server (`include_str!("assets/index.html")`).
- Build & verify with `bazel build //...` (requires Rattle 0.2.0 toolchain + Bazel 9.3.1).
- Run end-to-end tests with `python3 tests/smoke_test.py ./bazel-bin/rattlepdf`.
