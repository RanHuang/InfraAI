#!/usr/bin/env python3
"""Submit an OTLP root/child span pair and verify it through the Langfuse v2
observations API, which is the supported read path for Langfuse v4."""

import argparse
import base64
import json
import os
import secrets
import sys
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path


class TraceError(RuntimeError):
    def __init__(self, code):
        super().__init__(code)
        self.code = code


def load_secrets(path):
    values = {}
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if not line or line.startswith("#"):
            continue
        key, value = line.split("=", 1)
        values[key] = value
    return values


def build_payload(state):
    def span(span_id, name, offset, parent=None):
        result = {
            "traceId": state["trace_id"],
            "spanId": span_id,
            "name": name,
            "kind": 1,
            "startTimeUnixNano": str(state["start_ns"] + offset),
            "endTimeUnixNano": str(state["start_ns"] + 1000000 + offset),
            "status": {"code": 1},
            "attributes": [
                {
                    "key": "langfuse.environment",
                    "value": {"stringValue": "infraai-post-check"},
                }
            ],
        }
        if parent is not None:
            result["parentSpanId"] = parent
        return result

    return {
        "resourceSpans": [{
            "resource": {
                "attributes": [{
                    "key": "service.name",
                    "value": {"stringValue": "infraai-runtime-check"},
                }]
            },
            "scopeSpans": [{
                "scope": {"name": "infraai.runtime", "version": "1.0"},
                "spans": [
                    span(state["root_id"], "runtime-check-root", 0),
                    span(
                        state["child_id"], "runtime-check-child", 100000,
                        state["root_id"],
                    ),
                ],
            }],
        }]
    }


def matches(observations, state):
    root = None
    child = None
    for observation in observations:
        if observation.get("id") == state["root_id"]:
            root = observation
        if observation.get("id") == state["child_id"]:
            child = observation
    if root is None:
        root = next(
            (
                item for item in observations
                if item.get("name") == "runtime-check-root"
            ),
            None,
        )
    if child is None:
        child = next(
            (
                item for item in observations
                if item.get("name") == "runtime-check-child"
            ),
            None,
        )
    return bool(
        root and child
        and root.get("traceId") == child.get("traceId") == state["trace_id"]
        and child.get("parentObservationId") in (
            root.get("id"), state["root_id"]
        )
    )


def basic_auth(secret_values):
    token = (
        secret_values["LANGFUSE_INIT_PROJECT_PUBLIC_KEY"]
        + ":"
        + secret_values["LANGFUSE_INIT_PROJECT_SECRET_KEY"]
    )
    return base64.b64encode(token.encode()).decode()


def parse_body(raw):
    if not raw:
        return None
    try:
        return json.loads(raw.decode("utf-8"))
    except (UnicodeError, ValueError):
        return None


def request_json(url, method="GET", auth=None, body=None, timeout=5):
    headers = {"Accept": "application/json"}
    if auth is not None:
        headers["Authorization"] = "Basic " + auth
    data = None
    if body is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(body).encode()
    request = urllib.request.Request(
        url, data=data, headers=headers, method=method
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.status, parse_body(response.read())
    except urllib.error.HTTPError as error:
        return error.code, parse_body(error.read())
    except (urllib.error.URLError, OSError):
        raise TraceError("request_failed")


def save_state(path, state):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    with open(temporary, "w", encoding="utf-8") as stream:
        json.dump(state, stream, sort_keys=True)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())
    os.chmod(temporary, 0o600)
    os.replace(temporary, path)


def new_state():
    return {
        "trace_id": uuid.uuid4().hex,
        "root_id": secrets.token_hex(8),
        "child_id": secrets.token_hex(8),
        "start_ns": time.time_ns(),
        "posted": False,
    }


def submit(url, auth, state):
    status, body = request_json(
        url + "/api/public/otel/v1/traces",
        method="POST",
        auth=auth,
        body=build_payload(state),
        timeout=30,
    )
    if status in (401, 403):
        raise TraceError("unauthorized")
    if status not in (200, 201, 202, 207):
        raise TraceError("otlp_post_failed")
    if isinstance(body, dict):
        errors = body.get("errors") or []
        partial = body.get("partialSuccess") or {}
        if errors or partial.get("rejectedSpans", 0):
            raise TraceError("otlp_rejected")


def fetch_observations(url, auth, state):
    status, body = request_json(
        url + "/api/public/v2/observations?traceId=" + state["trace_id"],
        auth=auth,
        timeout=5,
    )
    if status in (401, 403):
        raise TraceError("unauthorized")
    if status == 404:
        return None
    if status != 200 or not isinstance(body, dict):
        return None
    observations = body.get("data")
    if not isinstance(observations, list):
        return None
    return observations


def run_check(url, secrets_path, state_path, timeout=120):
    state_path = Path(state_path)
    if state_path.exists():
        state = json.loads(state_path.read_text(encoding="utf-8"))
    else:
        state = new_state()
        save_state(state_path, state)

    secret_values = load_secrets(secrets_path)
    auth = basic_auth(secret_values)

    if not state.get("posted"):
        submit(url, auth, state)
        state["posted"] = True
        save_state(state_path, state)

    deadline = time.monotonic() + timeout
    while True:
        observations = fetch_observations(url, auth, state)
        if observations is not None and matches(observations, state):
            return {
                "ok": True,
                "trace_id": state["trace_id"],
                "root_id": state["root_id"],
                "child_id": state["child_id"],
            }
        if time.monotonic() >= deadline:
            raise TraceError("trace_not_found")
        time.sleep(2)


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Verify Langfuse OTLP parent/child traces"
    )
    parser.add_argument("--url", required=True)
    parser.add_argument("--secrets-file", required=True)
    parser.add_argument("--state-file", required=True)
    parser.add_argument("--timeout", type=int, default=120)
    args = parser.parse_args(argv)
    try:
        result = run_check(
            args.url, args.secrets_file, args.state_file, args.timeout
        )
    except TraceError as error:
        print(
            json.dumps({"ok": False, "error": error.code}),
            file=sys.stderr,
        )
        return 1
    except Exception:
        print(
            json.dumps({"ok": False, "error": "trace_check_failed"}),
            file=sys.stderr,
        )
        return 1
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
