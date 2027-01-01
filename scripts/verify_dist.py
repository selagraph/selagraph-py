#!/usr/bin/env python3
"""Verify the release distributions built by .github/workflows/release.yml.

Every platform wheel bundles the engine cdylib (selagraph-ffi) and must carry
the platform tag setup.py was asked for through SELAGRAPH_WHEEL_PLATFORM. The
release builds manylinux (x86_64, aarch64), musllinux (x86_64, aarch64),
macOS and Windows x64 wheels; the sdist is the pure-Python loader and must
not carry a platform library.

Modes:
  --sdist           dist/ holds exactly the one sdist, with no library
  --platform TAG    dist/ holds exactly the wheel for TAG, with its library
  --all             dist/ holds the sdist and the wheel for every platform
"""

from __future__ import annotations

import argparse
import os
import sys
import tarfile
import tomllib
import zipfile

# The release platforms, each with the engine library its wheel bundles.
# Windows arm64 is not built: the engine's static MSVC native stack is x64
# only (scripts/ci/install-windows.ps1 selects `-arch=x64`), so a win_arm64
# wheel has no librnp/Botan to link; see README.md.
WHEEL_LIBRARIES = {
    "manylinux_2_28_x86_64": "selagraph/libselagraph.so",
    "manylinux_2_28_aarch64": "selagraph/libselagraph.so",
    "musllinux_1_2_x86_64": "selagraph/libselagraph.so",
    "musllinux_1_2_aarch64": "selagraph/libselagraph.so",
    "macosx_11_0_x86_64": "selagraph/libselagraph.dylib",
    "macosx_11_0_arm64": "selagraph/libselagraph.dylib",
    "win_amd64": "selagraph/selagraph.dll",
}


def read_version():
    with open("pyproject.toml", "rb") as handle:
        return tomllib.load(handle)["project"]["version"]


def expected_sdist(version):
    return f"selagraph-{version}.tar.gz"


def expected_wheel(version, platform):
    return f"selagraph-{version}-py3-none-{platform}.whl"


def check_sdist_file(path):
    name = os.path.basename(path)
    with tarfile.open(path) as archive:
        members = archive.getnames()
    libraries = [m for m in members if m.endswith((".so", ".dylib", ".dll"))]
    if libraries:
        sys.exit(f"{name} carries platform libraries: {libraries}")
    if not any(m.endswith("src/selagraph/__init__.py") for m in members):
        sys.exit(f"{name} lacks src/selagraph/__init__.py")
    print(f"{name}: sdist without platform library ({len(members)} entries)")


def check_wheel_file(path, platform):
    name = os.path.basename(path)
    member = WHEEL_LIBRARIES[platform]
    with zipfile.ZipFile(path) as wheel:
        members = wheel.namelist()
    if member not in members:
        sys.exit(f"{name} does not bundle {member}")
    print(f"{name}: bundles {member} ({len(members)} entries)")


def check_sdist(version):
    found = sorted(os.listdir("dist"))
    expected = [expected_sdist(version)]
    if found != expected:
        sys.exit(f"expected only {expected} in dist/, found {found}")
    check_sdist_file(os.path.join("dist", expected[0]))


def check_platform(version, platform):
    found = sorted(os.listdir("dist"))
    expected = [expected_wheel(version, platform)]
    if found != expected:
        sys.exit(f"expected only {expected} in dist/, found {found}")
    check_wheel_file(os.path.join("dist", expected[0]), platform)


def check_all(version):
    wheels = {platform: expected_wheel(version, platform) for platform in WHEEL_LIBRARIES}
    expected = sorted([expected_sdist(version), *wheels.values()])
    found = sorted(os.listdir("dist"))
    if found != expected:
        sys.exit(f"unexpected dist/ contents:\n  expected: {expected}\n  found:    {found}")
    check_sdist_file(os.path.join("dist", expected_sdist(version)))
    for platform, name in wheels.items():
        check_wheel_file(os.path.join("dist", name), platform)
    print(f"release dist is complete: sdist + {len(wheels)} wheels")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--sdist", action="store_true")
    mode.add_argument("--platform", choices=sorted(WHEEL_LIBRARIES))
    mode.add_argument("--all", action="store_true")
    args = parser.parse_args()
    version = read_version()
    if args.sdist:
        check_sdist(version)
    elif args.platform:
        check_platform(version, args.platform)
    else:
        check_all(version)


if __name__ == "__main__":
    main()
