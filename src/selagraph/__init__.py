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
    "ABI_VERSION",
    "abi_version",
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
    "diff",
    "merge",
    "review",
    "convert",
    "render",
    "protect",
    "verify_chain",
    "lock",
    "import_lml",
    "export_lml",
    "lml_round_trip",
    "profile_info",
    "profile_validate",
    "evaluator_check",
]
__version__ = "0.0.10"

#: The C ABI major this runtime binds (``SELAGRAPH_ABI_VERSION`` of the
#: engine header). The loaded engine must report the same major.
ABI_VERSION = 1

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
    "selagraph_diff": [ctypes.c_char_p, ctypes.c_char_p],
    "selagraph_merge": [
        ctypes.c_char_p,
        ctypes.c_char_p,
        ctypes.c_char_p,
        ctypes.c_char_p,
    ],
    "selagraph_review": [ctypes.c_char_p, ctypes.c_char_p],
    "selagraph_convert": [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_char_p],
    "selagraph_render": [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_char_p],
    "selagraph_protect": [ctypes.c_char_p, ctypes.c_char_p],
    "selagraph_verify_chain": [ctypes.c_char_p, ctypes.c_char_p],
    "selagraph_lock": [ctypes.c_char_p],
    "selagraph_import_lml": [ctypes.c_char_p],
    "selagraph_export_lml": [ctypes.c_char_p],
    "selagraph_lml_round_trip": [ctypes.c_char_p],
    "selagraph_profile_info": [ctypes.c_char_p],
    "selagraph_profile_validate": [ctypes.c_char_p],
    "selagraph_evaluator_check": [ctypes.c_char_p, ctypes.c_char_p],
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
        try:
            abi_function = lib.selagraph_abi_version
        except AttributeError as error:
            raise OSError(
                "the loaded Selagraph engine lacks selagraph_abi_version; "
                "build selagraph-ffi from the engine version pinned in "
                "pyproject.toml"
            ) from error
        abi_function.argtypes = []
        abi_function.restype = ctypes.c_uint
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
        major = abi_function()
        if major != ABI_VERSION:
            raise OSError(
                f"the loaded Selagraph engine implements C ABI major {major}, "
                f"but this runtime binds C ABI major {ABI_VERSION}"
            )
        _LIB = lib
    return _LIB


def _encode(text: Optional[str]) -> Optional[bytes]:
    """Encode an optional text argument; None passes a NULL C string."""
    return None if text is None else text.encode("utf-8")


def _json_text(
    value: Optional[Union[Mapping[str, Any], str]], argument: str
) -> Optional[bytes]:
    """Encode an optional JSON object argument: a mapping or its JSON text."""
    if value is None:
        return None
    if isinstance(value, str):
        return value.encode("utf-8")
    if isinstance(value, Mapping):
        return json.dumps(dict(value)).encode("utf-8")
    raise TypeError(f"{argument} must be a mapping or a JSON object string")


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


def abi_version() -> int:
    """The C ABI major the loaded engine implements."""
    return int(_engine().selagraph_abi_version())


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


def evaluate(
    source: str,
    options: Optional[Union[Mapping[str, Any], str]] = None,
) -> Dict[str, Any]:
    """Evaluate a document and return its evaluated graph as JSON.

    ``options`` is an optional mapping (or its JSON encoding) with either
    value:

    ``limits``
        an object of the evaluator's baseline budgets ``steps``,
        ``iterations``, ``depth`` and ``output`` (the document's own
        ``limits { ... }`` node overrides the fields it names);
    ``inputs``
        an object of external input name to JSON value, bound before the
        document's own ``let`` bindings.

    Returns ``{"ok": True, "graph": {...}}`` or ``{"ok": False,
    "diagnostics": [...]}``, or ``{"ok": False, "error": "..."}`` for an
    unknown option.
    """
    return _call("selagraph_evaluate", _encode(source), _json_text(options, "options"))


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
    "target", "served"}, ...]}`` — with ``description``, and for an unserved
    target ``diagnostic`` and ``reason`` where present — from the projection
    declarations of the document's loaded models (an empty array when they
    declare no projection), or diagnostics.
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


def diff(base: str, source: str) -> Dict[str, Any]:
    """Semantic diff of two Selagraph documents (Extension 10).

    Returns ``{"ok": True, "equal": True, "diff": []}`` when the graphs are
    equal, ``{"ok": True, "equal": False, "diff": [...]}`` where each change
    names its ``kind``, ``target`` and operation fields, or ``{"ok": False,
    "diagnostics": [...]}`` when a document does not parse or the graphs do
    not share a root type (SG-Diff-004).
    """
    return _call("selagraph_diff", _encode(base), _encode(source))


def merge(
    base: str,
    ours: str,
    theirs: str,
    policy: Optional[str] = None,
) -> Dict[str, Any]:
    """Three-way merge of ``ours`` and ``theirs`` against a common ``base``.

    ``policy`` resolves conflicts: ``"ours"``, ``"theirs"`` or ``"both"``;
    None leaves conflicts unresolved. Returns ``{"ok": True, "conflicts":
    [...], "text": "...", "document": {...}}`` when clean or resolved (a
    resolved conflict names its ``resolution``), ``{"ok": False,
    "diagnostics": [...], "conflicts": [...]}`` with SG-Diff-002 per
    unresolved conflict, or ``{"ok": False, "error": "..."}`` for an unknown
    policy.
    """
    return _call(
        "selagraph_merge",
        _encode(base),
        _encode(ours),
        _encode(theirs),
        _encode(policy),
    )


def review(source: Optional[str], base: Optional[str] = None) -> Dict[str, Any]:
    """List the review annotations of a document (Extension 10).

    ``source`` is the reviewed document and ``base`` an optional baseline;
    with a baseline the result also carries the semantic diff from ``base``
    to ``source`` (``equal`` and ``diff``). When ``source`` is None and
    ``base`` is given, ``base`` is reviewed alone. Returns ``{"ok": True,
    "reviews": [{"path", "reviewer", "date", "target", "state", "text"},
    ...]}`` or ``{"ok": False, "diagnostics": [...], "reviews": [...]}``
    when an annotation state is invalid (SG-Diff-003) or a document does
    not parse (SG-Diff-004).
    """
    return _call("selagraph_review", _encode(base), _encode(source))


def convert(
    source: str,
    from_surface: str,
    to_surface: Optional[str] = None,
) -> Dict[str, Any]:
    """Convert a document between surfaces (Extension 2).

    Surfaces are ``sel``, ``asciidoc`` (``adoc``), ``markdown`` (``md``),
    ``rst``, ``cham``, ``pandoc-json`` (``pandoc``), ``niso-sts``, ``jats``,
    ``dita``, ``s1000d``, ``iirds``, ``aas-json`` (``aas``), ``linkml``,
    ``shacl``, ``owl`` (``turtle``) and ``xliff``. ``to_surface`` defaults to
    ``sel`` when None or empty. Returns ``{"ok": True, "text": "...",
    "losses": [{"path", "reason"}], "diagnostics": [...]}``, ``{"ok": False,
    "diagnostics": [...]}`` when the conversion fails, or ``{"ok": False,
    "error": "..."}`` for an unknown surface.
    """
    return _call(
        "selagraph_convert",
        _encode(source),
        _encode(from_surface),
        _encode(to_surface),
    )


def render(
    source: str,
    target: str,
    options: Optional[Union[Mapping[str, Any], str]] = None,
) -> Dict[str, Any]:
    """Render a document to a projection target with the render options.

    ``target`` is one of ``json``, ``yaml``, ``xml``, ``csv``, ``text``,
    ``jsonld``, ``html``, ``pdf``, ``svg``, ``epub``, ``toml``, ``lml``,
    ``urn``, ``rdf``, ``mathml``, ``latex``, ``omml``, ``openmath``, ``cml``,
    ``skos``, ``rxl``, ``niso-sts``, ``jats``, ``dita``, ``s1000d``,
    ``iirds``, ``aas-json``, ``linkml``, ``shacl``, ``owl``, ``xliff``,
    ``mermaid``, ``plantuml``, ``gml``, ``ps`` or ``png``.
    ``options`` is an optional
    mapping (or its JSON encoding) with any of ``theme``, ``highlight``,
    ``stream``, ``source_map``, ``locale``, ``view``, ``holder``,
    ``capabilities``, ``keys`` and ``now``. Returns ``{"ok": True,
    "output": "...", "losses": [{"path", "reason"}], ...}`` — with
    ``source_map`` or ``chunks`` where requested, and ``output_hex`` instead
    of ``output`` when the bytes are not valid UTF-8 — ``{"ok": False,
    "diagnostics": [...]}`` on failure, or ``{"ok": False, "error": "..."}``
    for unknown options.
    """
    return _call(
        "selagraph_render",
        _encode(source),
        _encode(target),
        _json_text(options, "options"),
    )


def protect(
    source: str,
    options: Optional[Union[Mapping[str, Any], str]] = None,
) -> Dict[str, Any]:
    """Protect a document (Extension 7).

    Classifies its nodes, encrypts protected content, mutes muted content
    into the declared store and signs its chain anchors. ``options`` is an
    optional mapping (or its JSON encoding) with any of ``holder``,
    ``capabilities``, ``keys``, ``now`` and ``target``. Returns ``{"ok":
    True, "target": "...", "output": "...", "classifications": {...},
    "anchors": [...], "muted": {...}, "protected": [...]}`` or
    ``{"ok": False, "diagnostics": [...]}``; unknown options return
    ``{"ok": False, "error": "..."}``.
    """
    return _call(
        "selagraph_protect",
        _encode(source),
        _json_text(options, "options"),
    )


def verify_chain(
    source: str,
    options: Optional[Union[Mapping[str, Any], str]] = None,
) -> Dict[str, Any]:
    """Verify the chain anchors of a document (Extension 7).

    ``options`` is an optional mapping (or its JSON encoding) with any of
    ``holder``, ``capabilities``, ``keys`` and ``now``. Returns ``{"ok":
    True, "anchors": [{"id", "path", "ok", "reason"}, ...]}`` (empty when
    the document carries no chain anchor) or ``{"ok": False, "diagnostics":
    [...]}`` with SG-Security-007 for a failed anchor.
    """
    return _call(
        "selagraph_verify_chain",
        _encode(source),
        _json_text(options, "options"),
    )


def lock(source: str) -> Dict[str, Any]:
    """Resolve the model imports of a document into lockfile content.

    Nothing is written to disk. Returns ``{"ok": True, "lock": "<yaml>",
    "entries": {<module>: {"version", "location", "checksum"}}}`` or
    ``{"ok": False, "diagnostics": [...]}``.
    """
    return _call("selagraph_lock", _encode(source))


def import_lml(source: str) -> Dict[str, Any]:
    """Parse canonical LML 1.0 text and return its canonical interchange report.

    Returns ``{"ok": True, "canonical": "...", "is_canonical": bool,
    "fixed_point": bool, "coverage": {...}, "requires": [...],
    "namespaces": [...], "diagnostics": [...]}``, or ``{"ok": False,
    "diagnostics": [...]}`` when the text does not parse.
    """
    return _call("selagraph_import_lml", _encode(source))


def export_lml(source: str) -> Dict[str, Any]:
    """Export a Selagraph document to canonical LML text.

    Returns ``{"ok": True, "output": "...", "fixed_point": bool}`` or
    ``{"ok": False, "diagnostics": [...]}`` when the document does not parse
    or evaluate.
    """
    return _call("selagraph_export_lml", _encode(source))


def lml_round_trip(source: str) -> Dict[str, Any]:
    """Verify a canonical LML load -> dump -> load round trip.

    Returns ``{"ok": True, "canonical": "...", "fixed_point": bool,
    "graph_preserved": bool}`` or ``{"ok": False, "diagnostics": [...]}``.
    """
    return _call("selagraph_lml_round_trip", _encode(source))


def profile_info(name: str) -> Dict[str, Any]:
    """Inspect a built-in canonical LML profile (``selm`` or ``primmel``).

    Returns ``{"ok": True, "profile": {...}, "manifest_lml": "...",
    "model_lml": "...", "capabilities": {...}, "diagnostics": [...]}``, or
    ``{"ok": False, "diagnostics": [...]}`` with SG-Profile-003 for an
    unknown profile.
    """
    return _call("selagraph_profile_info", _encode(name))


def profile_validate(source: str) -> Dict[str, Any]:
    """Validate a canonical LML profile manifest or profile-aware document.

    Returns the JSON validation report or ``{"ok": False, "diagnostics":
    [...]}``.
    """
    return _call("selagraph_profile_validate", _encode(source))


def evaluator_check(
    source: str,
    options: Optional[Union[Mapping[str, Any], str]] = None,
) -> Dict[str, Any]:
    """Delegate check, coverage, verdict or evaluation to the external evaluator.

    ``options`` is an optional mapping (or its JSON encoding) with any of
    ``query`` (``check``, ``coverage``, ``verdict`` or ``evaluate``; default
    ``check``), ``provider`` (``primmel`` by default; ``external:primmel`` is
    accepted as the legacy spelling), ``subject`` and ``roots`` (root
    directory strings for path confinement). Returns the structured outcome
    ``{"ok": ..., "status": ..., "provider": ..., "query": ...,
    "results": ..., "diagnostics": [...], "provenance": {...}}``, including
    the degraded diagnostic SG-Evaluator-001 when the evaluator is
    unavailable and SG-Evaluator-002 for an unknown query; no verdict is
    fabricated. A malformed ``options`` JSON string is refused with
    ``ValueError``.
    """
    return _call(
        "selagraph_evaluator_check",
        _encode(source),
        _json_text(options, "options"),
    )
