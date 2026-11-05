#!/usr/bin/env python3
"""Validate local Registry image identities and persist component release state."""

import argparse
import base64
import fcntl
import hashlib
import json
import os
import subprocess
import tempfile
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen


MANIFEST_ACCEPT = (
    "application/vnd.docker.distribution.manifest.v2+json, "
    "application/vnd.oci.image.manifest.v1+json"
)
INDEX_TYPES = {
    "application/vnd.docker.distribution.manifest.list.v2+json",
    "application/vnd.oci.image.index.v1+json",
}


class ImageReleaseError(RuntimeError):
    """Raised when an image release cannot be verified safely."""


def _run(argv):
    try:
        return subprocess.run(
            argv,
            check=True,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        ).stdout
    except subprocess.CalledProcessError as error:
        raise ImageReleaseError(f"docker_command_failed:{argv[1]}") from error


def _sha256(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_manifest(path, architecture):
    try:
        value = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise ImageReleaseError("release_manifest_invalid") from error
    archive_sha256 = value.get("archive_sha256")
    images = value.get("images")
    if not isinstance(archive_sha256, str) or len(archive_sha256) != 64:
        raise ImageReleaseError("release_manifest_archive_digest_invalid")
    if not isinstance(images, list) or not images:
        raise ImageReleaseError("release_manifest_images_invalid")
    for image in images:
        fields = ("source", "repository", "tag", "config_digest", "platform")
        if not all(isinstance(image.get(field), str) and image[field] for field in fields):
            raise ImageReleaseError("release_manifest_image_invalid")
        if image["platform"] != f"linux/{architecture}":
            raise ImageReleaseError("release_manifest_platform_mismatch")
        if not image["config_digest"].startswith("sha256:"):
            raise ImageReleaseError("release_manifest_config_digest_invalid")
    return value


def _read_env(path):
    values = {}
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if line and not line.startswith("#"):
            key, value = line.split("=", 1)
            values[key] = value
    return values


class RegistryClient:
    def __init__(self, endpoint, credentials_file, opener=urlopen):
        self.endpoint = endpoint
        self.credentials = _read_env(credentials_file)
        self.opener = opener

    def _authorization(self):
        username = self.credentials.get("REGISTRY_USERNAME")
        password = self.credentials.get("REGISTRY_PASSWORD")
        if not username or not password:
            raise ImageReleaseError("registry_credentials_invalid")
        token = base64.b64encode(f"{username}:{password}".encode()).decode()
        return f"Basic {token}"

    def _request(self, method, repository, reference, authenticated=False):
        request = Request(
            f"http://{self.endpoint}/v2/{repository}/manifests/{reference}",
            method=method,
            headers={"Accept": MANIFEST_ACCEPT},
        )
        if authenticated:
            request.add_header("Authorization", self._authorization())
        return self.opener(request, timeout=15)

    def _head(self, repository, tag):
        try:
            return self._request("HEAD", repository, tag)
        except HTTPError as error:
            if error.code != 401:
                raise ImageReleaseError(f"registry_manifest_head_failed:{error.code}") from error
        try:
            return self._request("HEAD", repository, tag, authenticated=True)
        except HTTPError as error:
            if error.code == 404:
                return None
            raise ImageReleaseError(f"registry_manifest_head_failed:{error.code}") from error

    def resolve_digest(self, repository, tag, expected_config_digest):
        response = self._head(repository, tag)
        if response is None:
            raise ImageReleaseError("registry_manifest_missing")
        content_type = response.headers.get("Content-Type", "").split(";", 1)[0]
        if content_type in INDEX_TYPES:
            raise ImageReleaseError("manifest_index_unsupported")
        digest = response.headers.get("Docker-Content-Digest")
        if not digest or not digest.startswith("sha256:"):
            raise ImageReleaseError("registry_manifest_digest_missing")
        try:
            with self._request("GET", repository, tag, authenticated=True) as manifest:
                payload = json.loads(manifest.read().decode("utf-8"))
        except (HTTPError, json.JSONDecodeError) as error:
            raise ImageReleaseError("registry_manifest_get_failed") from error
        if payload.get("config", {}).get("digest") != expected_config_digest:
            raise ImageReleaseError("registry_config_digest_mismatch")
        return digest


class Publisher:
    def __init__(self, endpoint, credentials_file, command=_run):
        self.endpoint = endpoint
        self.client = RegistryClient(endpoint, credentials_file)
        self.command = command

    def _inspect(self, reference):
        try:
            return json.loads(self.command([
                "docker", "image", "inspect", "--format", "{{json .}}", reference
            ]))
        except (ImageReleaseError, json.JSONDecodeError) as error:
            raise ImageReleaseError("local_image_inspect_failed") from error

    def publish(self, manifest_path, archive_path, architecture):
        manifest = load_manifest(manifest_path, architecture)
        if _sha256(archive_path) != manifest["archive_sha256"]:
            raise ImageReleaseError("archive_digest_mismatch")
        lock_path = Path(archive_path).parent / ".image-release.lock"
        lock_path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with lock_path.open("w") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            self.command(["docker", "load", "--input", str(archive_path)])
            released = []
            for image in manifest["images"]:
                local = self._inspect(image["source"])
                if local.get("Id") != image["config_digest"]:
                    raise ImageReleaseError("local_image_config_digest_mismatch")
                if local.get("Os") != "linux" or local.get("Architecture") != architecture:
                    raise ImageReleaseError("local_image_platform_mismatch")
                existing = self.client._head(image["repository"], image["tag"])
                if existing is None:
                    target = f"{self.endpoint}/{image['repository']}:{image['tag']}"
                    self.command(["docker", "tag", image["source"], target])
                    self.command(["docker", "push", target])
                digest = self.client.resolve_digest(
                    image["repository"], image["tag"], image["config_digest"]
                )
                reference = f"{self.endpoint}/{image['repository']}@{digest}"
                self.command(["docker", "pull", reference])
                self._inspect(reference)
                released.append({
                    "source": image["source"],
                    "reference": reference,
                    "digest": digest,
                    "config_digest": image["config_digest"],
                })
        return released


class ReleaseState:
    def __init__(self, state_dir):
        self.state_dir = Path(state_dir)
        self.path = self.state_dir / "images.json"

    def read(self):
        if not self.path.exists():
            return {"current": None, "previous": None, "candidate": None}
        return json.loads(self.path.read_text(encoding="utf-8"))

    def _write(self, value):
        self.state_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(
            "w", encoding="utf-8", dir=self.state_dir, delete=False
        ) as output:
            json.dump(value, output, sort_keys=True)
            output.write("\n")
            output.flush()
            os.fsync(output.fileno())
            temp_path = output.name
        os.chmod(temp_path, 0o600)
        os.replace(temp_path, self.path)

    def write_candidate(self, release, phase):
        state = self.read()
        state["candidate"] = {"release": release, "phase": phase}
        self._write(state)

    def commit_success(self, release_id):
        state = self.read()
        candidate = state.get("candidate") or {}
        release = candidate.get("release")
        if not release or release.get("release_id") != release_id:
            raise ImageReleaseError("release_candidate_missing")
        state["previous"] = state.get("current")
        state["current"] = release
        state["candidate"] = None
        self._write(state)


def main(argv=None):
    parser = argparse.ArgumentParser()
    subparsers = parser.add_subparsers(dest="command", required=True)
    candidate = subparsers.add_parser("write-candidate")
    candidate.add_argument("--state-dir", required=True)
    candidate.add_argument("--release", required=True)
    candidate.add_argument("--phase", default="prepared")
    publish = subparsers.add_parser("publish")
    publish.add_argument("--manifest", required=True)
    publish.add_argument("--archive", required=True)
    publish.add_argument("--credentials", required=True)
    publish.add_argument("--endpoint", default="127.0.0.1:5000")
    publish.add_argument("--architecture", required=True, choices=("amd64", "arm64"))
    commit = subparsers.add_parser("commit-success")
    commit.add_argument("--state-dir", required=True)
    commit.add_argument("--release-id", required=True)
    args = parser.parse_args(argv)
    if args.command == "write-candidate":
        state = ReleaseState(args.state_dir)
        state.write_candidate(json.loads(args.release), args.phase)
    elif args.command == "commit-success":
        state = ReleaseState(args.state_dir)
        state.commit_success(args.release_id)
    else:
        print(json.dumps(Publisher(
            args.endpoint, args.credentials
        ).publish(args.manifest, args.archive, args.architecture), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
