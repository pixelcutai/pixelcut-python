from __future__ import annotations

import json
import threading
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from email.parser import BytesParser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

import pytest

from pixelcut_ai import Pixelcut, _client, _http

JPEG = b"\xff\xd8\xff\xe0\x01\x02\x03\x04"


@dataclass
class Request:
    method: str
    path: str
    headers: Any
    json: Any = None
    form: dict[str, str] = field(default_factory=dict)
    files: dict[str, tuple[str, bytes]] = field(default_factory=dict)


Reply = tuple[int, Any]


class FakeApi:
    """A stand-in for the API that records requests and plays back responses."""

    def __init__(self) -> None:
        self.requests: list[Request] = []
        self.reply: Callable[[Request], Reply | None] = lambda request: None
        self.url = ""

    def client(self, **options: Any) -> Pixelcut:
        return Pixelcut("test-key", base_url=self.url, **options)

    def respond(self, request: Request) -> tuple[int, bytes]:
        self.requests.append(request)
        if request.path.startswith("/files/"):
            return 200, JPEG
        status, body = self.reply(request) or (200, {"result_url": f"{self.url}/files/out.jpg"})
        return status, body.encode() if isinstance(body, str) else json.dumps(body).encode()


@pytest.fixture
def api(monkeypatch: pytest.MonkeyPatch) -> Iterator[FakeApi]:
    fake = FakeApi()

    class Handler(BaseHTTPRequestHandler):
        def handle_any(self) -> None:
            raw = self.rfile.read(int(self.headers.get("Content-Length", 0)))
            request = Request(self.command, self.path, self.headers)
            kind = self.headers.get("Content-Type", "")
            if kind.startswith("application/json"):
                request.json = json.loads(raw)
            elif kind.startswith("multipart/form-data"):
                message = BytesParser().parsebytes(f"Content-Type: {kind}\r\n\r\n".encode() + raw)
                for part in message.get_payload():
                    name = part.get_param("name", header="content-disposition")
                    content = part.get_payload(decode=True)
                    if part.get_filename():
                        request.files[name] = (part.get_content_type(), content)
                    else:
                        request.form[name] = content.decode()
            status, body = fake.respond(request)
            self.send_response(status)
            self.send_header("Content-Length", str(len(body)))
            if 300 <= status < 400:
                self.send_header("Location", "/elsewhere")
            self.end_headers()
            self.wfile.write(body)

        do_GET = do_POST = handle_any

        def log_message(self, *args: Any) -> None:
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    fake.url = f"http://127.0.0.1:{server.server_port}"
    threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()
    monkeypatch.setattr(_http, "_backoff", lambda attempt: 0)
    monkeypatch.setattr(_client, "POLL_INTERVAL", 0.01)
    yield fake
    server.shutdown()
    server.server_close()
