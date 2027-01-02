# Changelog

## 0.0.10 — 2027-01-02

### Changed

- Pin the embedded engine to selagraph 0.0.22 (tag `selagraph-v0.0.22`),
  cut from the 686-case conformance suite (23 canonical LML interchange
  cases).
- Run the conformance tests against the 686-case suite: 686 passed, 0 failed.
- Follow the engine version scheme: Python `0.0.10` is engine major 0,
  engine minor 0, Python runtime patch 10 (`enginemajor.engineminor.runtimepatch`).
- Follow engine 0.0.22's additive projection matrix fields (`served`,
  `description`, `diagnostic` and `reason`) and its 36 projection targets,
  including the `ps` and `png` visual targets.

### Added

- Bind the C ABI version contract: `ABI_VERSION` (1 for Edition 1.0),
  `abi_version()`, and a load-time refusal when the library reports a
  different ABI major.

## 0.0.9 — 2027-01-01

### Changed

- Pin the embedded engine to selagraph 0.0.21 (tag `selagraph-v0.0.21`),
  cut from the 527-case conformance suite (19 new cases over the 508 of
  0.0.20: core-1 references, r7 recovery, ext-rules rules, core-2 templates,
  core-0 interoperability, and rst/markdown surfaces).
- Run the conformance tests against the 527-case suite: 527 passed, 0 failed.
- Engine 0.0.21 carries the same C ABI verbs, built-in vocabulary, render
  targets and `%PDF-2.0` (PDF/UA-2) output as 0.0.20.

### Added

- Cover every projection target of engine 0.0.21 in the render tests,
  including `epub`, `mermaid`, `plantuml` and `gml`.

## 0.0.8 — 2027-01-01

### Changed

- Pin the embedded engine to selagraph 0.0.20 (tag `selagraph-v0.0.20`).
- Follow engine 0.0.20: PDF render output is PDF/UA-2 (`%PDF-2.0`), and the
  built-in vocabulary now includes the diagram, GML, raster, matrix, vector,
  visual, primmel and selm types.

### Added

- Bind the engine 0.0.20 C ABI verbs: `import_lml`, `export_lml`,
  `lml_round_trip`, `profile_info`, `profile_validate` and `evaluator_check`.
- Release `musllinux_1_2_x86_64` and `musllinux_1_2_aarch64` wheels, built
  and tested inside the musllinux containers.
- Wheel inspection covers the musllinux platform tags
  (`scripts/verify_dist.py`).
- Document that Windows arm64 is not built: the engine's static MSVC native
  stack is x64-only.

### Fixed

- Update the built-in vocabulary and PDF header expectations for engine
  0.0.20, fixing the failing automated engine-pin pull request (#18).
