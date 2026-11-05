import io
import tempfile
import unittest
from pathlib import Path
import subprocess
import tarfile
import uuid

ROOT = Path(__file__).resolve().parents[1]


class ReleasePackageTests(unittest.TestCase):
    def test_gpu_and_local_model_dependencies_are_removed(self):
        deleted_modules = (
            "nvidia_container",
            "nvidia_cuda",
            "python_conda",
            "vllm",
            "llm-single",
            "embedding",
            "reranker",
            "ollama",
        )

        for module in deleted_modules:
            self.assertFalse((ROOT / "modules" / module).exists(), module)

        modules_list = (ROOT / "modules.list").read_text(encoding="utf-8")
        inventory = (
            ROOT / "ansible" / "inventory" / "children.yaml"
        ).read_text(encoding="utf-8")
        inventory_vars = (
            ROOT / "ansible" / "inventory" / "vars.yaml"
        ).read_text(encoding="utf-8")
        qdrant_vars = (ROOT / "modules" / "qdrant" / "vars.yaml").read_text(
            encoding="utf-8"
        )
        qdrant_config = (
            ROOT / "modules" / "qdrant" / "template" / "config.yaml"
        ).read_text(encoding="utf-8")

        for forbidden in deleted_modules:
            self.assertNotIn(forbidden, modules_list)
        self.assertNotIn("gpu:", inventory)
        self.assertIn(
            "qdrant_pkg: qdrant-x86_64-unknown-linux-musl-v{{qdrant_version}}.tar.gz",
            qdrant_vars,
        )
        self.assertNotIn("gpu_enabled", qdrant_vars)
        self.assertNotIn("qdrant_pkg_gpu", qdrant_vars)
        self.assertNotIn("qdrant_pkg_cpu", qdrant_vars)
        self.assertNotIn("llm_download_dir", inventory_vars)
        self.assertNotIn("gpu:", qdrant_config)
        self.assertNotIn("gpu_enabled", qdrant_config)
        self.assertNotIn("nvidia", qdrant_config.lower())

    def test_readme_states_cpu_agent_infrastructure_direction(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        for expected in (
            "单节点 CPU",
            "AI Agent",
            "GPU、CUDA、NVIDIA 和本地模型运行时依赖已从仓库移除",
            "后续阶段",
        ):
            self.assertIn(expected, readme)

    def test_readme_documents_cpu_observation_runtime(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("单节点 CPU", readme)
        self.assertIn("Langfuse", readme)
        self.assertIn("HTTP", readme)
        self.assertIn("HTTPS", readme)
        self.assertIn(
            "GPU、CUDA、NVIDIA 和本地模型运行时依赖已从仓库移除", readme
        )
        self.assertNotIn(
            "Langfuse 及其依赖的单节点 CPU 运行时迁移将在后续阶段", readme
        )

    def test_active_documentation_states_gpu_cleanup_is_complete(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        agents = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
        environment = (
            ROOT / "docs" / "guides" / "test-environment.md"
        ).read_text(encoding="utf-8")
        offline = (
            ROOT / "docs" / "guides" / "offline-packaging.md"
        ).read_text(encoding="utf-8")

        for document in (readme, agents, environment):
            self.assertIn("CPU", document)
        self.assertIn("后续阶段", readme)
        self.assertIn("independent CPU infrastructure", environment)
        self.assertIn("separate phase", agents)

        for forbidden in (
            "| CUDA |",
            "Nvidia Container Toolkit",
            "| Miniconda3 |",
            "| VLLM |",
            "| LLM |",
            "| ollama |",
        ):
            self.assertNotIn(forbidden, readme)
        self.assertNotIn("GPU-related modules remain", environment)
        self.assertNotIn("llm_download_dir", offline)

    def test_agent_governance_references_existing_project_documents(self):
        agents = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
        for path in (
            "tools/verify_release.sh",
            "docs/_template/component.md",
            "docs/guides/ansible-conventions.md",
            "docs/guides/offline-packaging.md",
            "docs/guides/test-environment.md",
        ):
            self.assertIn(path, agents)
            self.assertTrue((ROOT / path).is_file(), path)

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

            for module in (
                "nvidia_container",
                "nvidia_cuda",
                "python_conda",
                "vllm",
                "llm-single",
                "embedding",
                "reranker",
                "ollama",
            ):
                self.assertFalse(
                    any(
                        entry.startswith(f"{project_name}/modules/{module}/")
                        for entry in entries
                    ),
                    f"archive contains deleted module: {module}",
                )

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
            for required in (
                f"{project_name}/modules/postgresql/deploy.yaml",
                f"{project_name}/modules/postgresql/vars.yaml",
                f"{project_name}/modules/postgresql/download.yaml",
                f"{project_name}/modules/postgresql/pre_check.yaml",
                f"{project_name}/modules/postgresql/install.yaml",
                f"{project_name}/modules/postgresql/post_check.yaml",
                f"{project_name}/modules/postgresql/uninstall.yaml",
                f"{project_name}/modules/postgresql/template/start.sh.j2",
                f"{project_name}/modules/postgresql/template/postgresql.service.j2",
                f"{project_name}/modules/redis/deploy.yaml",
                f"{project_name}/modules/redis/vars.yaml",
                f"{project_name}/modules/redis/download.yaml",
                f"{project_name}/modules/redis/install.yaml",
                f"{project_name}/modules/redis/post_check.yaml",
                f"{project_name}/modules/redis/uninstall.yaml",
                f"{project_name}/modules/redis/template/redis.conf.j2",
                f"{project_name}/modules/redis/template/redis.service.j2",
                f"{project_name}/modules/clickhouse/deploy.yaml",
                f"{project_name}/modules/clickhouse/vars.yaml",
                f"{project_name}/modules/clickhouse/download.yaml",
                f"{project_name}/modules/clickhouse/install.yaml",
                f"{project_name}/modules/clickhouse/post_check.yaml",
                f"{project_name}/modules/clickhouse/template/config.xml.j2",
                f"{project_name}/modules/clickhouse/template/users.xml.j2",
                f"{project_name}/modules/clickhouse/template/clickhouse.service.j2",
                f"{project_name}/modules/minio/deploy.yaml",
                f"{project_name}/modules/minio/vars.yaml",
                f"{project_name}/modules/minio/download.yaml",
                f"{project_name}/modules/minio/install.yaml",
                f"{project_name}/modules/minio/post_check.yaml",
                f"{project_name}/modules/minio/template/minio.service.j2",
                f"{project_name}/modules/caddy/deploy.yaml",
                f"{project_name}/modules/caddy/vars.yaml",
                f"{project_name}/modules/caddy/download.yaml",
                f"{project_name}/modules/caddy/install.yaml",
                f"{project_name}/modules/caddy/post_check.yaml",
                f"{project_name}/modules/caddy/template/Caddyfile.j2",
                f"{project_name}/modules/caddy/template/start.sh.j2",
                f"{project_name}/modules/caddy/template/caddy.service.j2",
                f"{project_name}/modules/langfuse/deploy.yaml",
                f"{project_name}/modules/langfuse/download.yaml",
                f"{project_name}/modules/langfuse/pre_check.yaml",
                f"{project_name}/modules/langfuse/install.yaml",
                f"{project_name}/modules/langfuse/initialize.yaml",
                f"{project_name}/modules/langfuse/start_langfuse.yaml",
                f"{project_name}/modules/langfuse/post_check.yaml",
                f"{project_name}/modules/langfuse/uninstall.yaml",
                f"{project_name}/modules/langfuse/vars.yaml",
                f"{project_name}/modules/langfuse/files/runtime.py",
                f"{project_name}/modules/langfuse/files/check_trace.py",
                f"{project_name}/modules/langfuse/template/container-start.sh.j2",
                f"{project_name}/modules/langfuse/template/container.service.j2",
                f"{project_name}/modules/langfuse/template/langfuse.caddy.j2",
                f"{project_name}/modules/langfuse/template/runtime.env.j2",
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
            ("duplicate separator", f"{project_name}//docs/secret.md", 1),
            ("dot segment", f"{project_name}/./docs/secret.md", 1),
            ("parent segment", f"{project_name}/../docs/secret.md", 1),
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

    def test_release_verifier_rejects_absolute_archive_member_path(self):
        project_name = ROOT.name
        verifier = ROOT / "tools" / "verify_release.sh"
        with tempfile.TemporaryDirectory() as temp_dir:
            archive_path = Path(temp_dir) / "absolute-path.tar.gz"
            with tarfile.open(archive_path, "w:gz") as archive:
                content = b"controlled archive content"
                member = tarfile.TarInfo(f"/{project_name}/package.sh")
                member.size = len(content)
                archive.addfile(member, io.BytesIO(content))

            result = subprocess.run(
                ["bash", str(verifier), str(archive_path)],
                cwd=ROOT,
                capture_output=True,
                text=True,
            )

        self.assertNotEqual(result.returncode, 0, result.stdout)

    def test_release_verifier_rejects_member_outside_project_root(self):
        project_name = ROOT.name
        verifier = ROOT / "tools" / "verify_release.sh"
        with tempfile.TemporaryDirectory() as temp_dir:
            archive_path = Path(temp_dir) / "outside-project-root.tar.gz"
            with tarfile.open(archive_path, "w:gz") as archive:
                root = tarfile.TarInfo(f"{project_name}/")
                root.type = tarfile.DIRTYPE
                archive.addfile(root)

                content = b"controlled archive content"
                member = tarfile.TarInfo("docs/secret.md")
                member.size = len(content)
                archive.addfile(member, io.BytesIO(content))

            result = subprocess.run(
                ["bash", str(verifier), str(archive_path)],
                cwd=ROOT,
                capture_output=True,
                text=True,
            )

        self.assertNotEqual(result.returncode, 0, result.stdout)

    def test_release_verifier_rejects_raw_newline_archive_member_name(self):
        project_name = ROOT.name
        verifier = ROOT / "tools" / "verify_release.sh"
        with tempfile.TemporaryDirectory() as temp_dir:
            archive_path = Path(temp_dir) / "raw-newline.tar.gz"
            with tarfile.open(archive_path, "w:gz") as archive:
                root = tarfile.TarInfo(f"{project_name}/")
                root.type = tarfile.DIRTYPE
                archive.addfile(root)

                content = b"controlled archive content"
                member = tarfile.TarInfo(f"{project_name}/safe\nname")
                member.size = len(content)
                archive.addfile(member, io.BytesIO(content))

            result = subprocess.run(
                ["bash", str(verifier), str(archive_path)],
                cwd=ROOT,
                capture_output=True,
                text=True,
            )

        self.assertNotEqual(result.returncode, 0, result.stdout)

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
