"""The Python runtime for Selagraph.

Rust-first: the engine is written once in selagraph/selagraph-rs and this
package binds to it through the C ABI (selagraph-ffi). No rule of the language
is implemented here.

The engine is loaded from ``SELAGRAPH_LIB`` when set, otherwise from the
usual names beside the package or in ``target/release``.
"""

import ctypes
import json
import os
from pathlib import Path

__all__ = ["version", "parse"]
__version__ = "0.0.1"

_LIB = None


def _find_library():
    configured = os.environ.get("SELAGRAPH_LIB")
    if configured:
        return configured
    names = ("libselagraph.dylib", "libselagraph.so", "selagraph.dll")
    here = Path(__file__).resolve().parent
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
