"""Tests for the local-demo CLI helpers (no subprocess spawning)."""

from __future__ import annotations

import socket
from contextlib import closing
from pathlib import Path
from threading import Thread

import pytest

from axiom_w.cli.local_demo import _generate_replay, _wait_http


def test_generate_replay_skips_when_file_exists(tmp_path: Path) -> None:
    fp = tmp_path / "replay.jsonl"
    fp.write_text('{"kind":"heartbeat","payload":{}}\n')
    _generate_replay(fp, cycle="wltc", vehicle="2020_tesla_model_3", duration_s=5)
    # Untouched.
    assert fp.read_text().startswith('{"kind":"heartbeat"')


def test_wait_http_returns_true_when_server_up() -> None:
    """Spin up a tiny one-shot HTTP server, verify _wait_http picks it up."""
    from http.server import BaseHTTPRequestHandler, HTTPServer

    class _OK(BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b'{"ok": true}')

        def log_message(self, *_args: object) -> None:
            pass

    with closing(socket.socket()) as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]

    server = HTTPServer(("127.0.0.1", port), _OK)
    t = Thread(target=server.serve_forever, daemon=True)
    t.start()
    try:
        assert _wait_http(f"http://127.0.0.1:{port}/", timeout_s=3.0, label="ok")
    finally:
        server.shutdown()


def test_wait_http_returns_false_on_timeout() -> None:
    # Pick a free port that we never bind so no server is listening.
    with closing(socket.socket()) as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    assert (
        _wait_http(f"http://127.0.0.1:{port}/", timeout_s=0.5, label="never")
        is False
    )
