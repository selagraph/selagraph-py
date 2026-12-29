"""The Python runtime for Selagraph.

Rust-first: the engine is written once in selagraph/selagraph-rs and this
package binds to it through the C ABI (selagraph-ffi). No rule of the language
is implemented here.

The engine is loaded from the platform library bundled beside the package
when the wheel carries one, then from ``SELAGRAPH_LIB`` when set, then from
the usual names beside the package or in ``target/release``.
"""

import ctypes
import json
import os
from pathlib import Path

__all__ = [
    "version",
    "parse",
    "parse_json",
    "check",
    "evaluate",
    "project",
    "fmt",
    "test",
]
__version__ = "0.0.7"

_LIB = None


def _find_library():
    names = ("libselagraph.dylib", "libselagraph.so", "selagraph.dll")
    here = Path(__file__).resolve().parent
    for name in names:
        bundled = here / name
        if bundled.exists():
            return str(bundled)
    configured = os.environ.get("SELAGRAPH_LIB")
    if configured:
        return configured
    for base in (here, *here.parents):
        for name in names:
            for candidate in (base / name, base / "target" / "release" / name):
                if candidate.exists():
                    return str(candidate)
    raise OSError(
        "libselagraph not found: build selagraph-ffi "
        "(cargo build -p selagraph-ffi --release) or set SELAGRAPH_LIB"
    )


def _engine():
    global _LIB
    if _LIB is None:
        lib = ctypes.CDLL(_find_library())
        lib.selagraph_version.restype = ctypes.c_char_p
        lib.selagraph_parse.argtypes = [ctypes.c_char_p]
        lib.selagraph_parse.restype = ctypes.c_void_p
        lib.selagraph_parse_json.argtypes = [ctypes.c_char_p]
        lib.selagraph_parse_json.restype = ctypes.c_void_p
        lib.selagraph_check.argtypes = [ctypes.c_char_p]
        lib.selagraph_check.restype = ctypes.c_void_p
        lib.selagraph_evaluate.argtypes = [ctypes.c_char_p, ctypes.c_char_p]
        lib.selagraph_evaluate.restype = ctypes.c_void_p
        lib.selagraph_project.argtypes = [ctypes.c_char_p, ctypes.c_char_p]
        lib.selagraph_project.restype = ctypes.c_void_p
        lib.selagraph_fmt.argtypes = [ctypes.c_char_p]
        lib.selagraph_fmt.restype = ctypes.c_void_p
        lib.selagraph_test.argtypes = [ctypes.c_char_p]
        lib.selagraph_test.restype = ctypes.c_void_p
        lib.selagraph_string_free.argtypes = [ctypes.c_void_p]
        _LIB = lib
    return _LIB


def version() -> str:
    """The version of the engine."""
    return _engine().selagraph_version().decode()


def parse(source: str) -> dict:
    """Parse a Selagraph document.

    Returns ``{"ok": True}`` when the document reads, or
    ``{"ok": False, "diagnostics": [...]}`` with the stable codes of R3.
    """
    lib = _engine()
    raw = lib.selagraph_parse(source.encode())
    if not raw:
        raise ValueError("the engine refused the source")
    try:
        text = ctypes.string_at(raw).decode()
    finally:
        lib.selagraph_string_free(raw)
    return json.loads(text)


def _call(verb, *args):
    lib = _engine()
    raw = getattr(lib, verb)(*args)
    if not raw:
        raise ValueError("the engine refused the input")
    try:
        text = ctypes.string_at(raw).decode()
    finally:
        lib.selagraph_string_free(raw)
    return json.loads(text)


def parse_json(source: str) -> dict:
    """Parse a document and return its model graph as JSON.

    Returns ``{"ok": True, "graph": {...}}`` or the diagnostics of R3.
    """
    return _call("selagraph_parse_json", source.encode())


def check(source: str) -> dict:
    """Read a document and evaluate its assertions.

    Returns ``{"ok": True, "diagnostics": []}`` when the document is
    well-formed, or ``{"ok": False, "diagnostics": [...]}``.
    """
    return _call("selagraph_check", source.encode())


def evaluate(source: str, options=None) -> dict:
    """Evaluate a document and return its evaluated graph as JSON."""
    encoded = None if options is None else json.dumps(options).encode()
    return _call("selagraph_evaluate", source.encode(), encoded)


def project(source: str, target: str) -> dict:
    """Project a document to a target (``json`` today)."""
    return _call("selagraph_project", source.encode(), target.encode())


def fmt(source: str) -> dict:
    """Format a document in its canonical form.

    Returns ``{"ok": True, "text": "..."}`` — the canonical text — or
    ``{"ok": False, "diagnostics": [...]}`` when the document does not parse.
    """
    return _call("selagraph_fmt", source.encode())


def test(suite_dir: str) -> dict:
    """Run the conformance suite in ``suite_dir``.

    Returns ``{"ok": True, "passed": N, "failed": M, "failures": [...]}``
    when the directory is a suite, or ``{"ok": False, "error": "..."}`` when
    it is not.
    """
    return _call("selagraph_test", str(suite_dir).encode())
