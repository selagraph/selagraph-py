# Changelog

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
  with the engine's zig musl cross toolchain and tested in the musllinux
  containers.
- Wheel inspection covers the musllinux platform tags
  (`scripts/verify_dist.py`).
- Document that Windows arm64 is not built: the engine's static MSVC native
  stack is x64-only.

### Fixed

- Update the built-in vocabulary and PDF header expectations for engine
  0.0.20, fixing the failing automated engine-pin pull request (#18).
