import contextlib
import importlib.util
import io
import os
import tarfile
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load_verify_dist():
    path = ROOT / "scripts" / "verify_dist.py"
    spec = importlib.util.spec_from_file_location("verify_dist", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


VERIFY = None
try:
    VERIFY = load_verify_dist()
except ImportError:
    pass
PACKAGE_VERSION = "0.0.10"


def write_fake_sdist(dist, version):
    path = dist / VERIFY.expected_sdist(version)
    payload = b""
    with tarfile.open(path, "w:gz") as archive:
        info = tarfile.TarInfo(f"selagraph-{version}/src/selagraph/__init__.py")
        info.size = len(payload)
        archive.addfile(info, io.BytesIO(payload))
    return path


def write_fake_wheel(dist, version, platform, members=None):
    path = dist / VERIFY.expected_wheel(version, platform)
    if members is None:
        members = {"selagraph/__init__.py": b"", VERIFY.WHEEL_LIBRARIES[platform]: b""}
    with zipfile.ZipFile(path, "w") as wheel:
        for name, payload in members.items():
            wheel.writestr(name, payload)
    return path


@unittest.skipIf(VERIFY is None, "verify_dist requires Python 3.11+ (tomllib)")
class ReleaseDistributionTest(unittest.TestCase):
    def test_wheel_platforms_cover_manylinux_musllinux_macos_and_windows_x64(self):
        expected = {
            "manylinux_2_28_x86_64": "selagraph/libselagraph.so",
            "manylinux_2_28_aarch64": "selagraph/libselagraph.so",
            "musllinux_1_2_x86_64": "selagraph/libselagraph.so",
            "musllinux_1_2_aarch64": "selagraph/libselagraph.so",
            "macosx_11_0_x86_64": "selagraph/libselagraph.dylib",
            "macosx_11_0_arm64": "selagraph/libselagraph.dylib",
            "win_amd64": "selagraph/selagraph.dll",
        }
        self.assertEqual(VERIFY.WHEEL_LIBRARIES, expected)
        workflow = (ROOT / ".github/workflows/release.yml").read_text()
        for platform in expected:
            self.assertIn(platform, workflow)
        self.assertNotIn("win_arm64", VERIFY.WHEEL_LIBRARIES)
        self.assertIn("Windows arm64", workflow)
        self.assertIn("Windows arm64 is not built", (ROOT / "README.md").read_text())

    def test_pyproject_version_is_the_release_version(self):
        previous = os.getcwd()
        os.chdir(ROOT)
        try:
            self.assertEqual(VERIFY.read_version(), PACKAGE_VERSION)
        finally:
            os.chdir(previous)

    def test_expected_names_use_the_package_version(self):
        self.assertEqual(
            VERIFY.expected_sdist(PACKAGE_VERSION),
            f"selagraph-{PACKAGE_VERSION}.tar.gz",
        )
        self.assertEqual(
            VERIFY.expected_wheel(PACKAGE_VERSION, "musllinux_1_2_x86_64"),
            f"selagraph-{PACKAGE_VERSION}-py3-none-musllinux_1_2_x86_64.whl",
        )
        self.assertEqual(
            VERIFY.expected_wheel(PACKAGE_VERSION, "musllinux_1_2_aarch64"),
            f"selagraph-{PACKAGE_VERSION}-py3-none-musllinux_1_2_aarch64.whl",
        )

    def test_a_musllinux_wheel_must_bundle_its_engine_library(self):
        with tempfile.TemporaryDirectory() as directory:
            dist = Path(directory)
            wheel = write_fake_wheel(
                dist, PACKAGE_VERSION, "musllinux_1_2_aarch64"
            )
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                VERIFY.check_wheel_file(str(wheel), "musllinux_1_2_aarch64")
            self.assertIn("bundles selagraph/libselagraph.so", output.getvalue())

            missing = write_fake_wheel(
                dist,
                PACKAGE_VERSION,
                "musllinux_1_2_x86_64",
                members={"selagraph/__init__.py": b""},
            )
            with self.assertRaises(SystemExit):
                VERIFY.check_wheel_file(str(missing), "musllinux_1_2_x86_64")

    def test_complete_release_distribution_includes_musllinux_wheels(self):
        with tempfile.TemporaryDirectory() as directory:
            dist = Path(directory) / "dist"
            dist.mkdir()
            write_fake_sdist(dist, PACKAGE_VERSION)
            for platform in VERIFY.WHEEL_LIBRARIES:
                write_fake_wheel(dist, PACKAGE_VERSION, platform)
            previous = os.getcwd()
            os.chdir(directory)
            try:
                output = io.StringIO()
                with contextlib.redirect_stdout(output):
                    VERIFY.check_all(PACKAGE_VERSION)
                self.assertIn(
                    f"release dist is complete: sdist + "
                    f"{len(VERIFY.WHEEL_LIBRARIES)} wheels",
                    output.getvalue(),
                )
            finally:
                os.chdir(previous)

    def test_a_musllinux_platform_dist_holds_only_its_wheel(self):
        with tempfile.TemporaryDirectory() as directory:
            dist = Path(directory) / "dist"
            dist.mkdir()
            write_fake_wheel(dist, PACKAGE_VERSION, "musllinux_1_2_x86_64")
            previous = os.getcwd()
            os.chdir(directory)
            try:
                output = io.StringIO()
                with contextlib.redirect_stdout(output):
                    VERIFY.check_platform(PACKAGE_VERSION, "musllinux_1_2_x86_64")
                self.assertIn(
                    f"selagraph-{PACKAGE_VERSION}-py3-none-musllinux_1_2_x86_64.whl",
                    output.getvalue(),
                )
            finally:
                os.chdir(previous)

    def test_a_sdist_carries_no_platform_library(self):
        with tempfile.TemporaryDirectory() as directory:
            dist = Path(directory)
            sdist = write_fake_sdist(dist, PACKAGE_VERSION)
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                VERIFY.check_sdist_file(str(sdist))
            self.assertIn("sdist without platform library", output.getvalue())


if __name__ == "__main__":
    unittest.main()
