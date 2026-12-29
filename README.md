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

The engine library is loaded from the platform library bundled in the wheel
(`selagraph/libselagraph.*`) when present, then from `SELAGRAPH_LIB` when set,
then from the usual names beside the package or in `target/release`.

## Development

```sh
# build the engine's C ABI (from a checkout of selagraph-rs)
cargo build -p selagraph-ffi --release --manifest-path ../selagraph-rs/Cargo.toml
SELAGRAPH_LIB=../selagraph-rs/target/release/libselagraph.so python3 -m unittest discover -s tests
```

The specification is the Core and Extension series at
[selagraph.org/docs](https://www.selagraph.org/docs/); the conformance suite is
[selagraph/testsuite](https://github.com/selagraph/testsuite).

## Status

The C ABI verbs are bound (`version`, `parse`, `parse_json`, `check`,
`evaluate`, `project`, `fmt`, `test`). The release workflow builds the engine
cdylib and bundles it in a platform-tagged wheel (`py3-none-<platform>`); the
sdist carries the loader only.
