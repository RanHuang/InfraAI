import unittest
from pathlib import Path
import subprocess
import tarfile
import uuid

ROOT = Path(__file__).resolve().parents[1]


class ReleasePackageTests(unittest.TestCase):
    def test_package_archive_excludes_development_assets_and_python_caches(self):
        version = f"test-{uuid.uuid4().hex}"
        project_name = ROOT.name
        package = ROOT / f"{project_name}-{version}.tar.gz"
        try:
            subprocess.run(
                ["bash", "package.sh", version],
                cwd=ROOT,
                check=True,
            )
            with tarfile.open(package, "r:gz") as archive:
                entries = archive.getnames()

            for prefix in (
                f"{project_name}/docs/",
                f"{project_name}/tests/",
                f"{project_name}/AGENTS.md",
                f"{project_name}/.git/",
                f"{project_name}/.pytest_cache/",
            ):
                self.assertFalse(
                    any(entry.startswith(prefix) for entry in entries),
                    f"archive contains development asset: {prefix}",
                )
            self.assertFalse(
                any("/__pycache__/" in entry for entry in entries),
                "archive contains a Python bytecode cache",
            )
            self.assertFalse(
                any(entry.endswith((".pyc", ".pyo")) for entry in entries),
                "archive contains compiled Python bytecode",
            )
        finally:
            package.unlink(missing_ok=True)

    def test_release_verifier_checks_all_development_asset_prefixes(self):
        verifier = (ROOT / "tools" / "verify_release.sh").read_text(encoding="utf-8")
        for expected in (
            '"${ProjectName}/docs/"',
            '"${ProjectName}/AGENTS.md"',
            '"${ProjectName}/.git/"',
            '"${ProjectName}/tests/"',
            '"${ProjectName}/.pytest_cache/"',
            'bash "$DEPLOY_ROOT/package.sh"',
            'tar tzf "$package"',
            "'/__pycache/'",
            r"'\.pyc$'",
            r"'\.pyo$'",
        ):
            self.assertIn(expected, verifier)
        self.assertNotIn("infra-access", verifier)

    def test_package_excludes_development_assets_and_python_caches(self):
        package = (ROOT / "package.sh").read_text(encoding="utf-8")
        for directive in (
            "--exclude=${ProjectName}/.git",
            "--exclude=${ProjectName}/docs",
            "--exclude=${ProjectName}/AGENTS.md",
            "--exclude=${ProjectName}/tests",
            "--exclude=__pycache__",
            "--exclude=*.pyc",
            "--exclude=*.pyo",
            "--exclude=.pytest_cache",
            "--exclude=${ProjectName}/*.tar.gz",
        ):
            self.assertIn(directive, package)
