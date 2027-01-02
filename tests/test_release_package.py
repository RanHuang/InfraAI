import io
import tempfile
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
        current_revision = ROOT / "current_revision"
        had_current_revision = current_revision.exists()
        original_current_revision = (
            current_revision.read_bytes() if had_current_revision else None
        )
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
                f"{project_name}/.agents/",
                f"{project_name}/.git/",
                f"{project_name}/.pytest_cache/",
            ):
                self.assertFalse(
                    any(entry.startswith(prefix) for entry in entries),
                    f"archive contains development asset: {prefix}",
                )
            for required in (
                f"{project_name}/install.sh",
                f"{project_name}/config/configure.py",
                f"{project_name}/modules/postgresql/deploy.yaml",
                f"{project_name}/modules/mariadb/deploy.yaml",
                f"{project_name}/modules/mysql/deploy.yaml",
                f"{project_name}/modules/mysql/bootstrap.yaml",
                f"{project_name}/modules/mysql/check_instance.py",
                f"{project_name}/modules/redis/deploy.yaml",
                f"{project_name}/modules/clickhouse/deploy.yaml",
                f"{project_name}/modules/minio/deploy.yaml",
                f"{project_name}/modules/caddy/deploy.yaml",
                f"{project_name}/modules/langfuse/deploy.yaml",
                f"{project_name}/modules/langfuse/files/runtime.py",
                f"{project_name}/modules/langfuse/files/check_trace.py",
                f"{project_name}/utils/target/image_release.py",
                f"{project_name}/utils/target/generate_secrets.py",
                f"{project_name}/utils/target/render_file.py",
                f"{project_name}/tools/langfuse/package_artifacts.py",
            ):
                self.assertIn(required, entries)
            for forbidden in (
                "/secrets.env",
                "/web.env",
                "/worker.env",
                "/runtime.env",
                "/postgresql.env",
                "/mariadb.cnf",
                "/mariadb-client.cnf",
                "/mysql-client.cnf",
                "/bootstrap.sql",
                "/minio.env",
            ):
                self.assertFalse(
                    any(entry.endswith(forbidden) for entry in entries),
                    f"archive contains generated runtime file: {forbidden}",
                )
            self.assertFalse(
                any("/state/" in entry for entry in entries),
                "archive contains runtime state",
            )
            self.assertFalse(
                any("langfuse-artifacts" in entry for entry in entries),
                "archive contains an artifact preparation directory",
            )
            self.assertFalse(
                any("offline-output" in entry for entry in entries),
                "archive contains an artifact preparation directory",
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
            if had_current_revision:
                current_revision.write_bytes(original_current_revision)
            else:
                current_revision.unlink(missing_ok=True)

    def test_release_verifier_accepts_clean_and_rejects_forbidden_and_malformed_paths(
        self,
    ):
        project_name = ROOT.name
        verifier = ROOT / "tools" / "verify_release.sh"
        cases = (
            ("clean", f"{project_name}/package.sh", 0),
            ("forbidden", f"{project_name}/docs/secret.md", 1),
            ("project skill", f"{project_name}/.agents/skills/test/SKILL.md", 1),
            ("duplicate separator", f"{project_name}//docs/secret.md", 1),
            ("dot segment", f"{project_name}/./docs/secret.md", 1),
            ("parent segment", f"{project_name}/../docs/secret.md", 1),
            ("absolute path", f"/{project_name}/package.sh", 1),
            ("outside project root", "docs/secret.md", 1),
            ("raw newline", f"{project_name}/safe\nname", 1),
            ("openwebui runtime secrets", f"{project_name}/tools/openwebui/runtime.env", 1),
            ("openwebui instance config", f"{project_name}/tools/openwebui/deployment.env", 1),
            ("openwebui config template", f"{project_name}/tools/openwebui/deployment.env.example", 0),
        )
        with tempfile.TemporaryDirectory() as temp_dir:
            for name, member_name, expected_status in cases:
                archive_path = Path(temp_dir) / f"{name}.tar.gz"
                with tarfile.open(archive_path, "w:gz") as archive:
                    root = tarfile.TarInfo(f"{project_name}/")
                    root.type = tarfile.DIRTYPE
                    archive.addfile(root)

                    content = b"controlled archive content"
                    member = tarfile.TarInfo(member_name)
                    member.size = len(content)
                    archive.addfile(member, io.BytesIO(content))

                result = subprocess.run(
                    ["bash", str(verifier), str(archive_path)],
                    cwd=ROOT,
                    capture_output=True,
                    text=True,
                )

                with self.subTest(name=name):
                    if expected_status == 0:
                        self.assertEqual(result.returncode, 0, result.stderr)
                    else:
                        self.assertNotEqual(result.returncode, 0, result.stdout)

    def test_packager_keeps_openwebui_template_and_excludes_instance_files(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            project = Path(temp_dir) / ROOT.name
            project.mkdir()
            (project / ".git").symlink_to(ROOT / ".git", target_is_directory=True)
            (project / "package.sh").write_bytes((ROOT / "package.sh").read_bytes())
            tools = project / "tools" / "openwebui"
            tools.mkdir(parents=True)
            for name in ("runtime.env", "deployment.env", "deployment.env.example"):
                (tools / name).write_text("controlled test fixture\n")
            subprocess.run(
                ["bash", "package.sh", "fixture"], cwd=project,
                capture_output=True, text=True, check=True,
            )
            with tarfile.open(project / f"{ROOT.name}-fixture.tar.gz") as archive:
                entries = archive.getnames()
            prefix = f"{ROOT.name}/tools/openwebui/"
            self.assertIn(prefix + "deployment.env.example", entries)
            self.assertNotIn(prefix + "runtime.env", entries)
            self.assertNotIn(prefix + "deployment.env", entries)
