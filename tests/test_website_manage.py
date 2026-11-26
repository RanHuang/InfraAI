import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch


class WebsiteManageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = Path(__file__).resolve().parents[1] / "tools/website/manage.py"
        spec = importlib.util.spec_from_file_location("website_manage", path)
        cls.manage = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.manage)

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name).resolve()
        self.storage = self.base / "storage"
        self.storage.mkdir()
        self.root = self.storage / "openlearning-site"
        self.source = self.base / "public"
        self.source.mkdir()
        for name in self.manage.REQUIRED:
            path = self.source / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("<!doctype html><title>缓步札记</title>")
        self.patch = patch.object(self.manage, "DATA_ROOT", self.storage)
        self.patch.start()
        self.addCleanup(self.patch.stop)

    def stage(self, release="r1"):
        return self.manage.stage(self.source, self.root, release)

    def test_stage_checksums_files_and_keeps_inventory_outside_public(self):
        self.stage()
        self.manage.verify(self.root, "r1")
        self.assertFalse((self.root / "releases/r1/manifest.json").exists())
        self.assertEqual((self.root / "releases/r1/index.html").stat().st_mode & 0o777, 0o644)
        self.assertEqual((self.root / "metadata").stat().st_mode & 0o777, 0o700)
        with self.assertRaises(ValueError):
            self.stage()

    def test_root_validation_does_not_create_or_follow_unsafe_paths(self):
        unsafe = [self.base / "other", self.storage, self.storage / "nested/site",
                  str(self.storage) + "/../escape", self.storage / "bad\nroot"]
        for root in unsafe:
            with self.subTest(root=root), self.assertRaises(ValueError):
                self.manage.stage(self.source, root, "r1")
        with patch.object(self.manage.os, "getuid", return_value=os.getuid() + 1):
            with self.assertRaises(ValueError):
                self.stage()
        self.assertFalse(self.root.exists())
        linked = self.storage / "linked"
        linked.symlink_to(self.source, target_is_directory=True)
        with self.assertRaises(ValueError):
            self.manage.stage(self.source, linked, "r1")
        self.storage.rename(self.base / "storage-old")
        with self.assertRaises(ValueError):
            self.stage()
        self.assertFalse(self.storage.exists())

    def test_rejects_unsafe_release_ids(self):
        for release in ["../escape", "", "/tmp/escape", "r\n} malicious", ".hidden"]:
            with self.subTest(release=release), self.assertRaises(ValueError):
                self.stage(release)

    def test_rejects_missing_hidden_symlink_and_source_files(self):
        (self.source / "404.html").unlink()
        with self.assertRaises(ValueError):
            self.stage()
        (self.source / "404.html").write_text("404")
        for name in [".env", "deploy.py", "bad\nname.html", ".git/config"]:
            path = self.source / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("not public")
            with self.subTest(name=name), self.assertRaises(ValueError):
                self.stage()
            path.unlink()
            if path.parent.name == ".git":
                path.parent.rmdir()
        (self.source / "linked.html").symlink_to(self.source / "index.html")
        with self.assertRaises(ValueError):
            self.stage()

    def test_inventory_rejects_tampering_extra_files_and_escape(self):
        self.stage()
        public = self.root / "releases/r1"
        page = public / "index.html"
        original = page.read_bytes()
        page.write_bytes(b"changed")
        with self.assertRaises(ValueError):
            self.manage.verify(self.root, "r1")
        page.write_bytes(original)
        extra = public / "extra.html"
        extra.write_text("extra")
        with self.assertRaises(ValueError):
            self.manage.verify(self.root, "r1")
        extra.unlink()
        manifest = self.root / "metadata/releases/r1.json"
        inventory = json.loads(manifest.read_text())
        inventory["files"]["../escape"] = "0" * 64
        manifest.write_text(json.dumps(inventory))
        with self.assertRaises(ValueError):
            self.manage.verify(self.root, "r1")

    def test_activate_and_rollback_restore_previous_bytes(self):
        self.stage()
        self.manage.activate(self.root, "r1")
        self.assertEqual(self.manage.status(self.root)["current"], "r1")
        original = (self.root / "current/index.html").read_bytes()
        (self.source / "index.html").write_text("second release")
        self.stage("r2")
        self.manage.activate(self.root, "r2")
        self.assertEqual(self.manage.status(self.root)["previous"], "r1")
        self.manage.rollback(self.root)
        self.assertEqual((self.root / "current/index.html").read_bytes(), original)
        self.assertEqual(self.manage.status(self.root), {"current": "r1", "previous": "r2"})

    def test_failed_validation_and_atomic_switch_leave_current_unchanged(self):
        self.stage()
        self.manage.activate(self.root, "r1")
        self.stage("r2")
        page = self.root / "releases/r2/index.html"
        original = page.read_bytes()
        page.write_text("tampered")
        with self.assertRaises(ValueError):
            self.manage.activate(self.root, "r2")
        page.write_bytes(original)
        replace = self.manage.os.replace

        def fail_current(source, target):
            if Path(target).name == "current":
                raise OSError("controlled failure")
            return replace(source, target)

        with patch.object(self.manage.os, "replace", side_effect=fail_current):
            with self.assertRaises(OSError):
                self.manage.activate(self.root, "r2")
        self.assertEqual(self.manage.status(self.root), {"current": "r1", "previous": None})
        self.assertFalse(list(self.root.glob(".current-*")))

    def test_rollback_refuses_corrupted_previous_and_external_current(self):
        self.stage()
        with self.assertRaises(ValueError):
            self.manage.rollback(self.root)
        self.manage.activate(self.root, "r1")
        self.stage("r2")
        self.manage.activate(self.root, "r2")
        (self.root / "releases/r1/index.html").write_text("tampered")
        with self.assertRaises(ValueError):
            self.manage.rollback(self.root)
        self.assertEqual(self.manage.status(self.root)["current"], "r2")
        (self.root / "current").unlink()
        (self.root / "current").symlink_to(self.source)
        with self.assertRaises(ValueError):
            self.manage.status(self.root)

    def test_state_release_does_not_collide_with_activation_metadata(self):
        self.stage("state")
        self.manage.activate(self.root, "state")
        self.manage.verify(self.root, "state")
        self.stage("r2")
        self.manage.activate(self.root, "r2")
        self.manage.rollback(self.root)
        self.assertEqual(self.manage.status(self.root)["current"], "state")

    def test_verifier_refuses_unreadable_subdirectory(self):
        self.stage()
        blocked = self.root / "releases/r1/blocked"
        blocked.mkdir()
        (blocked / "extra.html").write_text("extra")
        blocked.chmod(0o000)
        self.addCleanup(blocked.chmod, 0o755)
        with self.assertRaises((ValueError, OSError)):
            self.manage.verify(self.root, "r1")

    def test_cli_usage_and_cyclic_path_errors_are_json(self):
        script = Path(self.manage.__file__)
        cycle = self.base / "cycle"
        cycle.symlink_to(cycle)
        for args in [[], ["unknown"], ["activate", "--root", str(self.root)],
                     ["status", "--root", str(cycle)]]:
            result = subprocess.run([sys.executable, str(script), *args],
                                    capture_output=True, text=True)
            with self.subTest(args=args):
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse(json.loads(result.stderr)["ok"])
                self.assertNotIn("Traceback", result.stderr)
