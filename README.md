# selagraph-py

The Python runtime for Selagraph.

Rust-first: the engine is written once in
[selagraph/selagraph-rs](https://github.com/selagraph/selagraph-rs) and this
package binds to it through the C ABI (`selagraph-ffi`). No rule of the
language is implemented here; the runtime is a loader and a call.

## Usage

```python
import selagraph

selagraph.version()                       # the engine version
selagraph.parse("~~ Scope\ntype: x.y\n")  # {"ok": False, "diagnostics": …}
```

Every verb returns the engine's JSON result as a Python dictionary and raises
`ValueError` when the engine refuses the input (a null pointer). Result strings
are freed with `selagraph_string_free`.

The engine library is loaded from the platform library bundled in the wheel
(`selagraph/libselagraph.*`) when present, then from `SELAGRAPH_LIB` when set,
then from the usual names beside the package or in `target/release`.

## API

All Edition 1.0 C ABI verbs of engine 0.0.21 are bound, and engine 0.0.22's
additive C ABI version contract is bound (`abi_version()`):

| Function | Engine verb | Result |
|---|---|---|
| `version()` | `selagraph_version` | the engine version string |
| `abi_version()` | `selagraph_abi_version` | the C ABI major the loaded engine implements (`1` for Edition 1.0) |
| `parse(source)` | `selagraph_parse` | `{"ok": true}` or diagnostics |
| `parse_json(source)` | `selagraph_parse_json` | `{"ok": true, "graph": …}` or diagnostics |
| `check(source)` | `selagraph_check` | `{"ok": true, "diagnostics": []}` or diagnostics |
| `evaluate(source, options=None)` | `selagraph_evaluate` | `{"ok": true, "graph": …}` or diagnostics |
| `project(source, target)` | `selagraph_project` | `{"ok": true, "output": …}` or diagnostics |
| `fmt(source)` | `selagraph_fmt` | `{"ok": true, "text": …}` or diagnostics |
| `test(suite_dir)` | `selagraph_test` | conformance report or `{"ok": false, "error": …}` |
| `test_files(files)` | `selagraph_test_files` | conformance report for an in-memory suite |
| `install_files(files)` | `selagraph_install_files` | `{"ok": true, "files": N}`; `{}` clears the map |
| `diagnostics(source)` | `selagraph_diagnostics` | live parse, static and evaluation diagnostics |
| `matrix(source)` | `selagraph_matrix` | `{"ok": true, "matrix": […]}` or diagnostics |
| `round_trip(source)` | `selagraph_round_trip` | `{"ok": true, "lossless": …, "differences": […]}` |
| `describe(type_value, source=None)` | `selagraph_describe` | `{"ok": true, "description": {…}}`; `source=None` uses built-in modules |
| `types(source=None)` | `selagraph_types` | `{"ok": true, "types": […]}`; `source=None` uses built-in modules |
| `materialize(source, format="json")` | `selagraph_materialize` | `{"ok": true, "instances": […]}` or diagnostics |
| `diff(base, source)` | `selagraph_diff` | `{"ok": true, "equal": …, "diff": […]}` or diagnostics |
| `merge(base, ours, theirs, policy=None)` | `selagraph_merge` | merged text and document, or unresolved conflicts |
| `review(source, base=None)` | `selagraph_review` | `{"ok": true, "reviews": […]}` and, with a baseline, `equal`/`diff` |
| `convert(source, from_surface, to_surface=None)` | `selagraph_convert` | `{"ok": true, "text": …, "losses": […], "diagnostics": […]}` |
| `render(source, target, options=None)` | `selagraph_render` | `{"ok": true, "output": …, "losses": […]}` with options |
| `protect(source, options=None)` | `selagraph_protect` | protected output, classifications, anchors and muted map |
| `verify_chain(source, options=None)` | `selagraph_verify_chain` | `{"ok": true, "anchors": […]}` or diagnostics |
| `lock(source)` | `selagraph_lock` | `{"ok": true, "lock": …, "entries": {…}}` or diagnostics |
| `import_lml(source)` | `selagraph_import_lml` | canonical LML interchange report (`canonical`, `is_canonical`, `fixed_point`, `coverage`, `requires`, `namespaces`) |
| `export_lml(source)` | `selagraph_export_lml` | `{"ok": true, "output": …, "fixed_point": …}` or diagnostics |
| `lml_round_trip(source)` | `selagraph_lml_round_trip` | `{"ok": true, "canonical": …, "fixed_point": …, "graph_preserved": …}` |
| `profile_info(name)` | `selagraph_profile_info` | built-in profile (`selm` or `primmel`): `profile`, `manifest_lml`, `model_lml`, `capabilities` |
| `profile_validate(source)` | `selagraph_profile_validate` | profile manifest/document validation report or diagnostics |
| `evaluator_check(source, options=None)` | `selagraph_evaluator_check` | evaluator outcome (`status`, `provider`, `query`, `results`, `diagnostics`, `provenance`) |

`test_files` and `install_files` accept either a mapping of path to text or its
JSON object encoding. `evaluate` accepts its `limits` and `inputs` options;
`render`, `protect`, `verify_chain` and `evaluator_check` accept their option
objects (a mapping or its JSON encoding). `evaluator_check` delegates the
`check`, `coverage`, `verdict` and `evaluate` queries to the external evaluator
(configured by `SELAGRAPH_PRIMMEL_EVALUATOR` or `SELAGRAPH_EVALUATOR`) and
reports the degraded diagnostic `SG-Evaluator-001` when it is unavailable.

## Development

```sh
# build the engine's C ABI (from a checkout of selagraph-rs)
cargo build -p selagraph-ffi --release --manifest-path ../selagraph-rs/Cargo.toml
SELAGRAPH_LIB=../selagraph-rs/target/release/libselagraph.so python3 -m unittest discover -s tests
```

The engine release the runtime binds is pinned in `pyproject.toml` under
`[tool.selagraph]` as `selagraph_engine_version` (separate from the Python
package version). The CI and release workflows check out `selagraph-rs` at tag
`selagraph-v<engine version>` and verify that the built engine reports that
version. The runtime declares `ABI_VERSION = 1` and refuses a library whose
`selagraph_abi_version()` reports another major.

The conformance suite tests are skipped unless `SELAGRAPH_SUITE` names a
`selagraph/testsuite` checkout; set `SELAGRAPH_ENGINE_VERSION` to also assert
the loaded engine's version. Engine 0.0.22 carries the 686-case suite (686
passed, 0 failed).

The specification is the Core and Extension series at
[selagraph.org/docs](https://www.selagraph.org/docs/); the conformance suite is
[selagraph/testsuite](https://github.com/selagraph/testsuite).

## Versioning

The Python package version has the form
`<engine major>.<engine minor>.<python runtime patch>`: the first two
components always equal the major and minor of the engine it binds, and the
third is the Python runtime's own patch. Python `0.0.10` therefore pins engine
0.0.22 (`selagraph-v0.0.22`) and is the tenth Python runtime patch on the
0.0 engine line.

The sdist carries only the pure-Python loader. On a platform without a
prebuilt wheel (for example Windows arm64 or a 32-bit architecture), install
the sdist, build `selagraph-ffi` from the pinned selagraph-rs tag locally, and
point `SELAGRAPH_LIB` at the resulting library (or place it beside the package
or on the library search path).

## Status

The Edition 1.0 C ABI verbs of engine 0.0.21 are bound (the table above),
together with engine 0.0.22's `selagraph_abi_version` contract; engine 0.0.22
is additive and also introduces `selagraph_lock_options` and the
`selagraph_registry_*` verbs. Engine 0.0.22
ships the 686-case conformance suite (`selagraph/testsuite`), which the
runtime runs in CI and in the release builds. The release
workflow builds the engine cdylib against the enprot native stack (static
Botan 3 and librnp) and bundles it in platform-tagged wheels:

| Platform | Wheel tag |
|---|---|
| Linux x86_64 (glibc 2.28+) | `py3-none-manylinux_2_28_x86_64` |
| Linux aarch64 (glibc 2.28+) | `py3-none-manylinux_2_28_aarch64` |
| Linux x86_64 (musl 1.2+) | `py3-none-musllinux_1_2_x86_64` |
| Linux aarch64 (musl 1.2+) | `py3-none-musllinux_1_2_aarch64` |
| macOS x86_64 (macOS 11+) | `py3-none-macosx_11_0_x86_64` |
| macOS arm64 (macOS 11+) | `py3-none-macosx_11_0_arm64` |
| Windows x86_64 | `py3-none-win_amd64` |

The wheels are self-contained: the bundled engine library links Botan and
librnp statically and needs no runtime library path (only the platform C++
runtime, which librnp also links). The sdist carries the loader only.

Windows arm64 is not built: the engine's static MSVC native stack
(`scripts/ci/install-windows.ps1`) is x64-only, so there is no arm64 enprot
C ABI library to bundle. On any other platform (for example Windows arm64, or
a 32-bit architecture), build `selagraph-ffi` from selagraph/selagraph-rs
locally and point `SELAGRAPH_LIB` at the library.
