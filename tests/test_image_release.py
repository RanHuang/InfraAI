import base64
import importlib.util
import json
from pathlib import Path
from urllib.error import HTTPError

import pytest


ROOT = Path(__file__).resolve().parents[1]
HELPER = ROOT / "utils" / "target" / "image_release.py"
DIGEST = "sha256:" + "a" * 64
CONFIG_DIGEST = "sha256:" + "b" * 64


def _load():
    spec = importlib.util.spec_from_file_location("target_image_release", HELPER)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Response:
    def __init__(self, status, headers=None, body=b""):
        self.status = status
        self.headers = headers or {}
        self._body = body

    def read(self):
        return self._body

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False


def test_manifest_head_retries_authenticated_request_on_401(tmp_path):
    module = _load()
    credentials = tmp_path / "client.env"
    credentials.write_text("REGISTRY_USERNAME=admin\nREGISTRY_PASSWORD=secret\n")
    calls = []

    def opener(request, timeout):
        calls.append(request)
        if len(calls) == 1:
            raise HTTPError(request.full_url, 401, "unauthorized", {}, None)
        if request.method == "HEAD":
            return Response(
                200,
                {
                    "Docker-Content-Digest": DIGEST,
                    "Content-Type": "application/vnd.oci.image.manifest.v1+json",
                },
            )
        return Response(
            200,
            {"Content-Type": "application/vnd.oci.image.manifest.v1+json"},
            json.dumps({"config": {"digest": CONFIG_DIGEST}}).encode(),
        )

    client = module.RegistryClient(
        "127.0.0.1:5000", credentials, opener=opener
    )

    assert client.resolve_digest("infraai/caddy", "2.10.2-amd64", CONFIG_DIGEST) == DIGEST
    assert calls[1].headers["Authorization"] == (
        "Basic " + base64.b64encode(b"admin:secret").decode()
    )


def test_manifest_index_is_rejected(tmp_path):
    module = _load()
    credentials = tmp_path / "client.env"
    credentials.write_text("REGISTRY_USERNAME=admin\nREGISTRY_PASSWORD=secret\n")

    def opener(request, timeout):
        return Response(
            200,
            {
                "Docker-Content-Digest": DIGEST,
                "Content-Type": "application/vnd.oci.image.index.v1+json",
            },
        )

    client = module.RegistryClient(
        "127.0.0.1:5000", credentials, opener=opener
    )

    with pytest.raises(module.ImageReleaseError, match="manifest_index_unsupported"):
        client.resolve_digest("infraai/caddy", "2.10.2-amd64", CONFIG_DIGEST)


def test_commit_success_rotates_current_and_previous(tmp_path):
    module = _load()
    state = module.ReleaseState(tmp_path)
    first = {"release_id": "first", "digest": DIGEST}
    second = {"release_id": "second", "digest": CONFIG_DIGEST}

    state.write_candidate(first, "prepared")
    state.commit_success("first")
    state.write_candidate(second, "prepared")
    state.commit_success("second")

    saved = json.loads((tmp_path / "images.json").read_text())
    assert saved["current"] == second
    assert saved["previous"] == first
    assert saved["candidate"] is None
