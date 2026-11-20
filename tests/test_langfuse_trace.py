import contextlib
import importlib.util
import io
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
TRACE_FILE = ROOT / "modules" / "langfuse" / "files" / "check_trace.py"
SECRET_FILE = ROOT / "utils" / "target" / "generate_secrets.py"


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def trace_module():
    return _load("langfuse_check_trace", TRACE_FILE)


@pytest.fixture(scope="module")
def secret_module():
    return _load("target_generate_secrets", SECRET_FILE)


@pytest.fixture
def secret_values(secret_module):
    return secret_module.new_values("langfuse")


def write_secrets(path, secret_module, values):
    path.write_text(secret_module.serialize("langfuse", values).decode())
    return path


def test_otlp_payload_contains_parent_child(trace_module):
    state = {
        "trace_id": "1" * 32, "root_id": "2" * 16,
        "child_id": "3" * 16, "start_ns": 1700000000000000000,
    }
    body = trace_module.build_payload(state)
    spans = body["resourceSpans"][0]["scopeSpans"][0]["spans"]
    assert spans[0]["traceId"] == spans[1]["traceId"] == state["trace_id"]
    assert spans[1]["parentSpanId"] == state["root_id"]
    assert "parentSpanId" not in spans[0]
    assert spans[0]["startTimeUnixNano"] < spans[0]["endTimeUnixNano"]


def test_matches_by_id_and_name(trace_module):
    state = {"trace_id": "1" * 32, "root_id": "2" * 16, "child_id": "3" * 16}
    observations = [
        {"id": state["root_id"], "traceId": state["trace_id"],
         "parentObservationId": None, "name": "root"},
        {"id": state["child_id"], "traceId": state["trace_id"],
         "parentObservationId": state["root_id"], "name": "child"},
    ]
    assert trace_module.matches(observations, state) is True
    renamed = [
        {"id": "r" * 16, "traceId": state["trace_id"],
         "parentObservationId": None, "name": "runtime-check-root"},
        {"id": "c" * 16, "traceId": state["trace_id"],
         "parentObservationId": "r" * 16, "name": "runtime-check-child"},
    ]
    assert trace_module.matches(renamed, state) is True
    renamed[1]["parentObservationId"] = "bad"
    assert trace_module.matches(renamed, state) is False


class FakeLangfuse:
    def __init__(self):
        self.payload = None
        self.posts = []
        self.gets = []
        self.trace_calls = 0
        self.post_status = 200
        self.post_body = {"partialSuccess": {"rejectedSpans": 0}}
        self.trace_sequence = ("not_found", "root_only", "full")
        self.known = {
            "trace_id": "1" * 32,
            "root_id": "2" * 16,
            "child_id": "3" * 16,
        }

    def ids(self):
        if self.payload is None:
            return self.known["trace_id"], self.known["root_id"], self.known["child_id"]
        spans = self.payload["resourceSpans"][0]["scopeSpans"][0]["spans"]
        return spans[0]["traceId"], spans[0]["spanId"], spans[1]["spanId"]

    def root(self):
        trace_id, root_id, _ = self.ids()
        return {
            "id": root_id, "traceId": trace_id,
            "parentObservationId": None, "name": "runtime-check-root",
        }

    def child(self):
        trace_id, root_id, child_id = self.ids()
        return {
            "id": child_id, "traceId": trace_id,
            "parentObservationId": root_id, "name": "runtime-check-child",
        }


def serve(fake):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def _send(self, status, body):
            payload = json.dumps(body).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def do_POST(self):
            length = int(self.headers.get("Content-Length", "0"))
            fake.posts.append({
                "path": self.path,
                "authorization": self.headers.get("Authorization"),
                "body": json.loads(self.rfile.read(length) or b"{}"),
            })
            fake.payload = fake.posts[-1]["body"]
            self._send(fake.post_status, fake.post_body)

        def do_GET(self):
            fake.gets.append({
                "path": self.path,
                "authorization": self.headers.get("Authorization"),
            })
            mode = fake.trace_sequence[
                min(fake.trace_calls, len(fake.trace_sequence) - 1)
            ]
            fake.trace_calls += 1
            if mode == "not_found":
                self._send(404, {"message": "not found"})
            elif mode == "root_only":
                self._send(200, {"data": [fake.root()], "meta": {}})
            else:
                self._send(200, {"data": [fake.root(), fake.child()], "meta": {}})

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server


@pytest.fixture
def running_server():
    servers = []

    def start(fake):
        server = serve(fake)
        servers.append(server)
        host, port = server.server_address
        return f"http://{host}:{port}/langfuse"

    yield start
    for server in servers:
        server.shutdown()
        server.server_close()


def test_run_check_posts_once_and_uses_v2_observations(
    trace_module, secret_module, secret_values, tmp_path, running_server,
    monkeypatch,
):
    fake = FakeLangfuse()
    url = running_server(fake)
    secrets_file = write_secrets(
        tmp_path / "secrets.env", secret_module, secret_values
    )
    state_file = tmp_path / "state.json"
    monkeypatch.setattr(trace_module.time, "sleep", lambda seconds: None)

    result = trace_module.run_check(url, secrets_file, state_file, timeout=30)

    assert result["ok"] is True
    assert len(fake.posts) == 1
    assert fake.posts[0]["path"] == "/langfuse/api/public/otel/v1/traces"
    assert fake.posts[0]["authorization"].startswith("Basic ")
    assert fake.trace_calls >= 3
    state = json.loads(state_file.read_text())
    assert all(
        request["path"] == (
            "/langfuse/api/public/v2/observations?traceId=" + state["trace_id"]
        )
        and request["authorization"] == fake.posts[0]["authorization"]
        for request in fake.gets
    )
    assert state["posted"] is True
    assert state_file.stat().st_mode & 0o077 == 0


def test_unauthorized_post_fails_without_retry(
    trace_module, secret_module, secret_values, tmp_path, running_server,
):
    fake = FakeLangfuse()
    fake.post_status = 401
    url = running_server(fake)
    secrets_file = write_secrets(
        tmp_path / "secrets.env", secret_module, secret_values
    )
    with pytest.raises(trace_module.TraceError) as error:
        trace_module.run_check(url, secrets_file, tmp_path / "state.json")
    assert error.value.code == "unauthorized"
    assert len(fake.posts) == 1
    assert fake.trace_calls == 0


def test_partial_success_rejection_fails(
    trace_module, secret_module, secret_values, tmp_path, running_server,
):
    fake = FakeLangfuse()
    fake.post_status = 207
    fake.post_body = {"partialSuccess": {"rejectedSpans": 1}}
    url = running_server(fake)
    secrets_file = write_secrets(
        tmp_path / "secrets.env", secret_module, secret_values
    )
    with pytest.raises(trace_module.TraceError) as error:
        trace_module.run_check(url, secrets_file, tmp_path / "state.json")
    assert error.value.code == "otlp_rejected"


def test_posted_state_resumes_without_resubmission(
    trace_module, secret_module, secret_values, tmp_path, running_server,
    monkeypatch,
):
    fake = FakeLangfuse()
    url = running_server(fake)
    secrets_file = write_secrets(
        tmp_path / "secrets.env", secret_module, secret_values
    )
    state = {
        "trace_id": fake.known["trace_id"],
        "root_id": fake.known["root_id"],
        "child_id": fake.known["child_id"],
        "start_ns": 1700000000000000000,
        "posted": True,
    }
    state_file = tmp_path / "state.json"
    state_file.write_text(json.dumps(state))
    fake.trace_sequence = ("full",)
    monkeypatch.setattr(trace_module.time, "sleep", lambda seconds: None)

    result = trace_module.run_check(url, secrets_file, state_file, timeout=30)
    assert result["trace_id"] == state["trace_id"]
    assert fake.posts == []
    assert fake.trace_calls == 1


def test_cli_error_output_does_not_leak_secrets(
    trace_module, secret_module, secret_values, tmp_path, running_server,
):
    fake = FakeLangfuse()
    fake.post_status = 401
    url = running_server(fake)
    secrets_file = write_secrets(
        tmp_path / "secrets.env", secret_module, secret_values
    )
    stderr = io.StringIO()
    with contextlib.redirect_stderr(stderr), contextlib.redirect_stdout(io.StringIO()):
        status = trace_module.main([
            "--url", url,
            "--secrets-file", str(secrets_file),
            "--state-file", str(tmp_path / "state.json"),
            "--timeout", "5",
        ])
    assert status == 1
    output = stderr.getvalue()
    assert '"ok": false' in output
    assert secret_values["LANGFUSE_INIT_PROJECT_SECRET_KEY"] not in output
