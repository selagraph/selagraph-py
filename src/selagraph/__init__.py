"""The Python runtime for Selagraph.

Rust-first: the engine is written once in selagraph/selagraph-rs and this
package binds to it through the C ABI (selagraph-ffi). No rule of the language
is implemented here.

The engine is loaded from the platform library bundled beside the package
when the wheel carries one, then from ``SELAGRAPH_LIB`` when set, then from
the usual names beside the package or in ``target/release``.

Every verb returns the engine's JSON result as a Python dictionary. Result
strings are always freed with ``selagraph_string_free``; a verb whose C
counterpart returns a null pointer (the engine refused the input) raises
``ValueError``.
"""

from __future__ import annotations

import ctypes
import json
import os
from collections.abc import Mapping
from pathlib import Path
from typing import Any, Dict, Optional, Union

__all__ = [
    "version",
    "parse",
    "parse_json",
    "check",
    "evaluate",
    "project",
    "fmt",
    "test",
    "test_files",
    "install_files",
    "diagnostics",
    "matrix",
    "round_trip",
    "describe",
    "types",
    "materialize",
]
__version__ = "0.0.7"

_LIB = None

# Every JSON-returning C ABI verb takes UTF-8 C strings (None passes NULL) and
# returns a heap-allocated JSON string freed with selagraph_string_free.
_JSON_VERBS = {
    "selagraph_parse": [ctypes.c_char_p],
    "selagraph_parse_json": [ctypes.c_char_p],
    "selagraph_check": [ctypes.c_char_p],
    "selagraph_evaluate": [ctypes.c_char_p, ctypes.c_char_p],
    "selagraph_project": [ctypes.c_char_p, ctypes.c_char_p],
    "selagraph_fmt": [ctypes.c_char_p],
    "selagraph_test": [ctypes.c_char_p],
    "selagraph_test_files": [ctypes.c_char_p],
    "selagraph_install_files": [ctypes.c_char_p],
    "selagraph_diagnostics": [ctypes.c_char_p],
    "selagraph_matrix": [ctypes.c_char_p],
    "selagraph_round_trip": [ctypes.c_char_p],
    "selagraph_describe": [ctypes.c_char_p, ctypes.c_char_p],
    "selagraph_types": [ctypes.c_char_p],
    "selagraph_materialize": [ctypes.c_char_p, ctypes.c_char_p],
}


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
        lib.selagraph_version.argtypes = []
        lib.selagraph_version.restype = ctypes.c_char_p
        for verb, argtypes in _JSON_VERBS.items():
            try:
                function = getattr(lib, verb)
            except AttributeError as error:
                raise OSError(
                    f"the loaded Selagraph engine lacks {verb}; build "
                    "selagraph-ffi from the engine version pinned in pyproject.toml"
                ) from error
            function.argtypes = argtypes
            function.restype = ctypes.c_void_p
        lib.selagraph_string_free.argtypes = [ctypes.c_void_p]
        lib.selagraph_string_free.restype = None
        _LIB = lib
    return _LIB


def _encode(text: Optional[str]) -> Optional[bytes]:
    """Encode an optional text argument; None passes a NULL C string."""
    return None if text is None else text.encode("utf-8")


def _json_text(value: Optional[Union[Mapping[str, str], str]], argument: str) -> Optional[bytes]:
    """Encode a mapping-of-path-to-text argument as the expected JSON object."""
    if value is None:
        return None
    if isinstance(value, str):
        return value.encode("utf-8")
    if isinstance(value, Mapping):
        return json.dumps(dict(value)).encode("utf-8")
    raise TypeError(
        f"{argument} must be a mapping of path to text or a JSON object string"
    )


def _call(verb: str, *args: Optional[bytes]) -> Dict[str, Any]:
    """Call a JSON-returning C ABI verb and decode its result."""
    lib = _engine()
    raw = getattr(lib, verb)(*args)
    if not raw:
        raise ValueError("the engine refused the input")
    try:
        text = ctypes.string_at(raw).decode("utf-8")
    finally:
        lib.selagraph_string_free(raw)
    return json.loads(text)


def version() -> str:
    """The version of the engine, as selagraph-rs declares it."""
    return _engine().selagraph_version().decode("utf-8")


def parse(source: str) -> Dict[str, Any]:
    """Parse a Selagraph document.

    Returns ``{"ok": True}`` when the document reads, or
    ``{"ok": False, "diagnostics": [...]}`` with the stable codes of R3.
    """
    return _call("selagraph_parse", _encode(source))


def parse_json(source: str) -> Dict[str, Any]:
    """Parse a document and return its model graph as JSON.

    Returns ``{"ok": True, "graph": {...}}`` or the diagnostics of R3.
    """
    return _call("selagraph_parse_json", _encode(source))


def check(source: str) -> Dict[str, Any]:
    """Read a document and evaluate its assertions.

    Returns ``{"ok": True, "diagnostics": []}`` when the document is
    well-formed, or ``{"ok": False, "diagnostics": [...]}``.
    """
    return _call("selagraph_check", _encode(source))


def evaluate(source: str, options: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Evaluate a document and return its evaluated graph as JSON.

    ``options`` is reserved for the evaluation options; pass None.
    """
    encoded = None if options is None else json.dumps(options).encode("utf-8")
    return _call("selagraph_evaluate", _encode(source), encoded)


def project(source: str, target: str) -> Dict[str, Any]:
    """Project a document to a target (``json`` today)."""
    return _call("selagraph_project", _encode(source), _encode(target))


def fmt(source: str) -> Dict[str, Any]:
    """Format a document in its canonical form.

    Returns ``{"ok": True, "text": "..."}`` — the canonical text — or
    ``{"ok": False, "diagnostics": [...]}`` when the document does not parse.
    """
    return _call("selagraph_fmt", _encode(source))


def test(suite_dir: str) -> Dict[str, Any]:
    """Run the conformance suite in ``suite_dir``.

    Returns ``{"ok": True, "passed": N, "failed": M, "failures": [...]}``
    when the directory is a suite, or ``{"ok": False, "error": "..."}`` when
    it is not.
    """
    return _call("selagraph_test", _encode(str(suite_dir)))


def test_files(files: Union[Mapping[str, str], str]) -> Dict[str, Any]:
    """Run a conformance suite supplied in memory (Selagraph R8).

    ``files`` maps each suite-relative path to the text of the file (a
    mapping, or its JSON object encoding). Returns the same result as
    :func:`test`: ``{"ok": True, "passed": N, "failed": M, "failures": [...]}``
    or ``{"ok": False, "error": "..."}``.
    """
    return _call("selagraph_test_files", _json_text(files, "files"))


def install_files(files: Union[Mapping[str, str], str]) -> Dict[str, Any]:
    """Install a virtual file map for resolving relative model imports.

    ``files`` maps each path relative to the working directory to the text of
    the file (a mapping, or its JSON object encoding); an empty mapping
    clears the installed files. Returns ``{"ok": True, "files": N}`` or
    ``{"ok": False, "error": "..."}``.
    """
    return _call("selagraph_install_files", _json_text(files, "files"))


def diagnostics(source: str) -> Dict[str, Any]:
    """Report the live diagnostics of a document in document order.

    Parses with recovery, then runs the static check and evaluation when
    parsing reports no diagnostic. Returns ``{"ok": True, "diagnostics": []}``
    when clean, or ``{"ok": False, "diagnostics": [...]}``.
    """
    return _call("selagraph_diagnostics", _encode(source))


def matrix(source: str) -> Dict[str, Any]:
    """The projection matrix of a document (Selagraph R4).

    Returns ``{"ok": True, "matrix": [{"type", "model", "projection",
    "target"}, ...]}`` from the projection declarations of the document's
    loaded models (an empty array when they declare no projection), or
    diagnostics.
    """
    return _call("selagraph_matrix", _encode(source))


def round_trip(source: str) -> Dict[str, Any]:
    """Round-trip a document through its canonical form.

    Returns ``{"ok": True, "lossless": True, "differences": []}`` when the
    canonical form preserves the graph, ``{"ok": True, "lossless": False,
    "differences": [...paths]}`` for a lossy round trip, or diagnostics when
    the document does not parse.
    """
    return _call("selagraph_round_trip", _encode(source))


def describe(type_value: str, source: Optional[str] = None) -> Dict[str, Any]:
    """Describe a type value in machine-readable form.

    ``source`` is the document whose resolved vocabulary answers the query;
    pass None to query the vocabulary of the built-in modules. Returns
    ``{"ok": True, "description": {...}}`` or diagnostics.
    """
    return _call("selagraph_describe", _encode(type_value), _encode(source))


def types(source: Optional[str] = None) -> Dict[str, Any]:
    """List the type values a document has available.

    The type values its nodes carry, then those of its resolved vocabulary;
    pass None to list the type values of the built-in modules. Returns
    ``{"ok": True, "types": [...]}`` or diagnostics.
    """
    return _call("selagraph_types", _encode(source))


def materialize(source: str, format: str = "json") -> Dict[str, Any]:
    """Materialize the typed nodes of a document through their models.

    ``format`` names a wire format a model's mappings declare (``json``,
    ``yaml``, ``xml``, ``toml``). Returns ``{"ok": True, "instances":
    [{"path", "type", "text"}]}`` or diagnostics.
    """
    return _call("selagraph_materialize", _encode(source), _encode(format))
