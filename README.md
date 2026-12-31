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

All C ABI verbs of engine 0.0.18 are bound:

| Function | Engine verb | Result |
|---|---|---|
| `version()` | `selagraph_version` | the engine version string |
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

`test_files` and `install_files` accept either a mapping of path to text or its
JSON object encoding. `evaluate` accepts its `limits` and `inputs` options;
`render`, `protect` and `verify_chain` accept their option objects (a mapping or
its JSON encoding).

## Development

```sh
# build the engine's C ABI (from a checkout of selagraph-rs)
cargo build -p selagraph-ffi --release --manifest-path ../selagraph-rs/Cargo.toml
SELAGRAPH_LIB=../selagraph-rs/target/release/libselagraph.so python3 -m unittest discover -s tests
```

The engine release the runtime binds is pinned in `pyproject.toml` under
`[tool.selagraph]` as `selagraph_engine_version` (independent of the Python
package version). The CI and release workflows check out `selagraph-rs` at tag
`selagraph-v<engine version>` and verify that the built engine reports that
version.

The conformance suite tests are skipped unless `SELAGRAPH_SUITE` names a
`selagraph/testsuite` checkout; set `SELAGRAPH_ENGINE_VERSION` to also assert
the loaded engine's version.

The specification is the Core and Extension series at
[selagraph.org/docs](https://www.selagraph.org/docs/); the conformance suite is
[selagraph/testsuite](https://github.com/selagraph/testsuite).

## Status

The C ABI verbs of engine 0.0.18 are bound (the table above). The release
workflow builds the engine cdylib against the enprot native stack (static
Botan 3 and librnp) and bundles it in platform-tagged wheels:

| Platform | Wheel tag |
|---|---|
| Linux x86_64 | `py3-none-manylinux_2_28_x86_64` |
| Linux aarch64 | `py3-none-manylinux_2_28_aarch64` |
| macOS x86_64 (macOS 11+) | `py3-none-macosx_11_0_x86_64` |
| macOS arm64 (macOS 11+) | `py3-none-macosx_11_0_arm64` |
| Windows x86_64 | `py3-none-win_amd64` |

The wheels are self-contained: the bundled engine library links Botan and
librnp statically and needs no runtime library path (only the platform C++
runtime, which librnp also links). The sdist carries the loader only.

On any other platform (for example Linux musl, or a 32-bit architecture),
build `selagraph-ffi` from selagraph/selagraph-rs locally and point
`SELAGRAPH_LIB` at the library.
