import importlib.util
import json
import os
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "tools" / "openwebui"


class OpenWebUIManageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = SOURCE / "manage.py"
        spec = importlib.util.spec_from_file_location("openwebui_manage", path)
        cls.manage = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.manage)

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name).resolve()
        self.app = self.base / "app"
        shutil.copytree(SOURCE, self.app)
        self.data_root = self.base / "storage"
        self.data_root.mkdir()
        self.write_config()

    def write_config(self, root=None):
        (self.app / "deployment.env").write_text(
            f"DATA_ROOT={root or self.data_root}\nPROJECT_NAME=openwebui-test\n"
            "HOST_PORT=3000\nWEBUI_URL=http://127.0.0.1:3000\nDEFAULT_MODELS=\n"
        )

    def prepare(self):
        return self.manage.prepare(self.app, api_key="test-api-key")

    def snapshot(self):
        self.prepare()
        data = self.data_root / "openwebui" / "data"
        (data / "webui.db").write_bytes(b"controlled database")
        (data / "webui.db-wal").write_bytes(b"controlled wal")
        (data / "webui.db-shm").write_bytes(b"controlled shm")

        def docker_copy(app, args):
            if args[0] == "cp":
                shutil.copytree(data, Path(args[-1]), dirs_exist_ok=True)
            return "container-id\n" if args[0] == "ps" else ""

        with patch.object(self.manage, "compose", side_effect=docker_copy):
            return self.manage.backup(self.app)

    def test_prepare_reuses_private_key_and_rejects_replacement(self):
        self.prepare()
        original = (self.app / "runtime.env").read_bytes()
        self.manage.prepare(self.app)
        self.assertEqual((self.app / "runtime.env").read_bytes(), original)
        self.assertEqual((self.app / "runtime.env").stat().st_mode & 0o777, 0o600)
        with self.assertRaises(ValueError):
            self.manage.prepare(self.app, api_key="different-key")
        self.assertEqual((self.app / "runtime.env").read_bytes(), original)

    def test_prepare_refuses_missing_unowned_and_nested_roots_without_creation(self):
        missing = self.base / "missing"
        self.write_config(missing)
        with self.assertRaises(ValueError):
            self.prepare()
        self.assertFalse(missing.exists())
        self.write_config(self.app)
        with self.assertRaises(ValueError):
            self.prepare()
        self.write_config()
        with patch.object(self.manage.os, "getuid", return_value=os.getuid() + 1):
            with self.assertRaises(ValueError):
                self.prepare()
        self.assertFalse((self.data_root / "openwebui").exists())

    def test_prepare_does_not_generate_new_secret_for_existing_database(self):
        data = self.data_root / "openwebui" / "data"
        data.mkdir(parents=True)
        (data / "webui.db").write_bytes(b"existing database")
        with self.assertRaises(ValueError):
            self.prepare()
        self.assertFalse((self.app / "runtime.env").exists())

    def test_invalid_api_key_and_runtime_file_do_not_leak_values(self):
        for key in ("", "test\nOTHER=value", "test key"):
            with self.assertRaises(ValueError) as error:
                self.manage.prepare(self.app, api_key=key)
            self.assertNotIn(key or "OTHER=value", str(error.exception))
        self.prepare()
        (self.app / "runtime.env").write_text("OPENAI_API_KEYS=test-api-key\n")
        with self.assertRaises(ValueError):
            self.manage.prepare(self.app)

    def test_verifier_rejects_tampering_extra_files_and_unsafe_paths(self):
        snapshot = self.snapshot()
        wal = snapshot / "data" / "webui.db-wal"
        original = wal.read_bytes()
        wal.write_bytes(b"tampered")
        with self.assertRaises(ValueError):
            self.manage.verify_backup(snapshot)
        wal.write_bytes(original)
        extra = snapshot / "unexpected"
        extra.write_bytes(b"extra")
        with self.assertRaises(ValueError):
            self.manage.verify_backup(snapshot)
        extra.unlink()
        manifest_path = snapshot / "manifest.json"
        manifest = json.loads(manifest_path.read_text())
        manifest["files"]["../escape"] = "0" * 64
        manifest_path.write_text(json.dumps(manifest))
        with self.assertRaises(ValueError):
            self.manage.verify_backup(snapshot)

    def test_verifier_rejects_symlink(self):
        snapshot = self.snapshot()
        db = snapshot / "data" / "webui.db"
        original = self.base / "db"
        db.rename(original)
        db.symlink_to(original)
        with self.assertRaises(ValueError):
            self.manage.verify_backup(snapshot)

    def test_restore_refuses_wrong_target_and_tampering_before_docker(self):
        snapshot = self.snapshot()
        other = self.base / "other-storage"
        other.mkdir()
        self.write_config(other)
        with patch.object(self.manage, "compose") as docker:
            with self.assertRaises(ValueError):
                self.manage.restore(self.app, snapshot)
            docker.assert_not_called()
        self.write_config()
        (snapshot / "data" / "webui.db").write_bytes(b"tampered")
        with patch.object(self.manage, "compose") as docker:
            with self.assertRaises(ValueError):
                self.manage.restore(self.app, snapshot)
            docker.assert_not_called()

    def test_failed_copy_restarts_service_and_retains_incomplete_backup(self):
        self.prepare()
        calls = []

        def failing_copy(app, args):
            calls.append(args[0])
            if args[0] == "cp":
                raise RuntimeError("copy failed")
            return "container-id\n" if args[0] == "ps" else ""

        with patch.object(self.manage, "compose", side_effect=failing_copy):
            with self.assertRaises(RuntimeError):
                self.manage.backup(self.app)
        self.assertEqual(calls[-1], "start")
        self.assertFalse(any(
            (self.data_root / "openwebui" / "backups").glob("*/manifest.json")
        ))

    def test_restore_preserves_previous_data_and_copies_verified_snapshot(self):
        snapshot = self.snapshot()
        data = self.data_root / "openwebui" / "data"
        (data / "webui.db").write_bytes(b"current database")

        def docker_copy(app, args):
            if args[0] == "cp":
                shutil.copytree(snapshot / "data", data, dirs_exist_ok=True)
            return ""

        with patch.object(self.manage, "compose", side_effect=docker_copy):
            quarantine = self.manage.restore(self.app, snapshot)
        self.assertEqual((quarantine / "webui.db").read_bytes(), b"current database")
        self.assertEqual((data / "webui.db").read_bytes(), b"controlled database")
