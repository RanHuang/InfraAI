import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class ReleasePackageTests(unittest.TestCase):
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
