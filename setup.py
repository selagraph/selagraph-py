"""Build the selagraph package with the engine library bundled.

The engine is the selagraph-ffi cdylib of selagraph/selagraph-rs. The C ABI
is built into ``src/selagraph/libselagraph.*`` before ``python -m build`` (the
CI and release workflows do that), so the wheel ships the platform library
and the loader finds it beside the package: no system library is needed.

Without the library the build is a pure-Python package (the loader falls back
to ``SELAGRAPH_LIB`` or a library on the search path).
"""

import os
from pathlib import Path

from setuptools import setup
from setuptools.command.bdist_wheel import bdist_wheel as _bdist_wheel
from setuptools.dist import Distribution

ROOT = Path(__file__).resolve().parent
LIBRARY_NAMES = ("libselagraph.dylib", "libselagraph.so", "selagraph.dll")


def bundled_library():
    for name in LIBRARY_NAMES:
        candidate = ROOT / "src" / "selagraph" / name
        if candidate.exists():
            return candidate
    return None


class BinaryDistribution(Distribution):
    """The package ships the engine library: the wheel is platform-tagged."""

    def has_ext_modules(self):
        return bundled_library() is not None


class bdist_wheel(_bdist_wheel):
    """Tag a wheel with the library ``py3-none-<platform>``: ctypes loads it.

    The platform is the interpreter's own, unless ``SELAGRAPH_WHEEL_PLATFORM``
    names it: the release builds in a manylinux container of a given policy
    and tags the wheel with that policy.
    """

    def get_tag(self):
        if bundled_library() is None:
            return super().get_tag()
        _, _, plat = super().get_tag()
        return "py3", "none", os.environ.get("SELAGRAPH_WHEEL_PLATFORM") or plat


setup(
    distclass=BinaryDistribution,
    cmdclass={"bdist_wheel": bdist_wheel},
)
