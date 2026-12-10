"""Requests to other sites, made only when someone connects an account or presses Post.

People type in their own Mastodon server, so every request is checked: https only, a real
public host name that doesn't resolve to a private or local address, and no redirects.
"""

from __future__ import annotations

import ipaddress
import json
import re
import socket
import ssl
import urllib.error
import urllib.request
import uuid
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urlencode, urlsplit

import truststore

USER_AGENT = "ArchiveHub/0.1 (+https://github.com/Discern-AI/ArchiveHub)"
MAX_RESPONSE = 5_000_000
HOST = re.compile(r"^(?=.{4,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}$")
_TLS = truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)


class ShareError(Exception):
    """A problem to show the person, with the HTTP status to answer with."""

    def __init__(self, message: str, status: int = 502):
        super().__init__(message)
        self.message = message
        self.status = status


def clean_host(text: str) -> str:
    """ "mastodon.social", "@me@mastodon.social" or "https://mastodon.social/" → the host."""
    host = text.strip().lower()
    host = re.sub(r"^https?://", "", host).split("/")[0]
    if "@" in host:
        host = host.rsplit("@", 1)[1]
    if not HOST.match(host):
        raise ShareError("Give the server's address, like mastodon.social.", 422)
    return host


def check_host(host: str) -> None:
    if not HOST.match(host):
        raise ShareError("That isn't a server address.", 422)
    try:
        infos = socket.getaddrinfo(host, 443, proto=socket.IPPROTO_TCP)
    except (socket.gaierror, UnicodeError) as e:
        raise ShareError(f"Couldn't find {host}. Check the address.", 422) from e
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if not ip.is_global:
            raise ShareError(f"{host} isn't a public server.", 422)


@dataclass
class Response:
    status: int
    body: bytes = b""
    headers: dict[str, str] = field(default_factory=dict)

    def json(self) -> Any:
        try:
            return json.loads(self.body or b"{}")
        except ValueError:
            return {}

    @property
    def ok(self) -> bool:
        return 200 <= self.status < 300


class _NoRedirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: ANN001
        return None


_opener = urllib.request.build_opener(_NoRedirects, urllib.request.HTTPSHandler(context=_TLS))


def _multipart(form: dict[str, str], files: dict[str, tuple[str, bytes, str]]):
    boundary = uuid.uuid4().hex
    out = bytearray()
    for k, v in form.items():
        out += f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n'.encode()
        out += str(v).encode() + b"\r\n"
    for k, (name, data, kind) in files.items():
        out += (f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"; '
                f'filename="{name}"\r\nContent-Type: {kind}\r\n\r\n').encode()  # fmt: skip
        out += data + b"\r\n"
    out += f"--{boundary}--\r\n".encode()
    return bytes(out), f"multipart/form-data; boundary={boundary}"


def call(
    method: str,
    url: str,
    *,
    headers: dict[str, str] | None = None,
    json_body: Any = None,
    form: dict[str, Any] | None = None,
    files: dict[str, tuple[str, bytes, str]] | None = None,
    data: bytes | None = None,
    content_type: str = "",
    timeout: float = 30,
) -> Response:
    parts = urlsplit(url)
    if parts.scheme != "https" or not parts.hostname:
        raise ShareError("Only secure (https) addresses can be used.", 422)
    check_host(parts.hostname)
    h = {"User-Agent": USER_AGENT, "Accept": "application/json", **(headers or {})}
    body = None
    if files is not None:
        body, h["Content-Type"] = _multipart(form or {}, files)
    elif json_body is not None:
        body, h["Content-Type"] = json.dumps(json_body).encode(), "application/json"
    elif form is not None:
        body = urlencode(form, doseq=True).encode()
        h["Content-Type"] = "application/x-www-form-urlencoded"
    elif data is not None:
        body, h["Content-Type"] = data, content_type or "application/octet-stream"
    req = urllib.request.Request(url, data=body, headers=h, method=method)  # noqa: S310
    try:
        with _opener.open(req, timeout=timeout) as r:
            return Response(r.status, r.read(MAX_RESPONSE), dict(r.headers))
    except urllib.error.HTTPError as e:
        return Response(e.code, e.read(MAX_RESPONSE) if e.fp else b"", dict(e.headers or {}))
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise ShareError(f"Couldn't reach {parts.hostname}. Try again later.") from e
