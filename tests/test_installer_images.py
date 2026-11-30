"""Copying images between registries over their web API, without Docker. The registry here is a
real web server on this machine, so redirects, uploads and tokens go through the real transport.
Written before the code."""

import base64
import hashlib
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

import pytest

from installer import core, images

MANIFEST_TYPE = "application/vnd.docker.distribution.manifest.v2+json"
INDEX_TYPE = "application/vnd.oci.image.index.v1+json"
PASSWORD = "VERY-SECRET-ACCESS-TOKEN"


def _digest(data: bytes) -> str:
    return "sha256:" + hashlib.sha256(data).hexdigest()


class Registry:
    """A small container registry. Blob downloads are redirected to a second server, as real ones do."""

    def __init__(self, password: str | None = None):
        self.password, self.blobs, self.manifests = password, {}, {}
        self.requests: list[tuple[str, str, str]] = []          # method, path, Authorization
        self.fail: list[int] = []                                # statuses to answer next uploads with
        self.corrupt = False
        self.cdn_auth: list[str] = []
        self.host = self._serve(self._handler(cdn=False))
        self.cdn = self._serve(self._handler(cdn=True))

    def _serve(self, handler):
        server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.__dict__.setdefault("servers", []).append(server)
        return f"127.0.0.1:{server.server_address[1]}"

    def close(self):
        for server in self.servers:
            server.shutdown()
            server.server_close()

    def add(self, tag: str, layers=(b"layer-one" * 1000, b"layer-two"), config=b'{"os":"linux"}'):
        for data in [config, *layers]:
            self.blobs[_digest(data)] = data
        manifest = json.dumps({"schemaVersion": 2, "mediaType": MANIFEST_TYPE,
                               "config": {"digest": _digest(config)},
                               "layers": [{"digest": _digest(x)} for x in layers]}).encode()
        self.manifests[tag] = self.manifests[_digest(manifest)] = (MANIFEST_TYPE, manifest)
        return manifest

    def _handler(self, cdn: bool):
        registry = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def _answer(self, status, body=b"", **headers):
                self.send_response(status)
                for name, value in headers.items():
                    self.send_header(name.replace("_", "-"), value)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                if self.command != "HEAD":
                    self.wfile.write(body)

            def do_GET(self):
                self._any()

            def do_HEAD(self):
                self._any()

            def do_POST(self):
                self._any()

            def do_PUT(self):
                self._any()

            def _any(self):
                url = urlsplit(self.path)
                body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
                auth = self.headers.get("Authorization", "")
                if cdn:
                    registry.cdn_auth.append(auth)
                    data = registry.blobs[url.path.lstrip("/")]
                    return self._answer(200, b"damaged" if registry.corrupt else data)
                registry.requests.append((self.command, url.path, auth))
                if url.path == "/token":
                    if registry.password:
                        expected = "Basic " + base64.b64encode(f"user:{registry.password}".encode()).decode()
                        if auth != expected:
                            return self._answer(401)
                    return self._answer(200, json.dumps({"token": "bearer-1"}).encode())
                if auth != "Bearer bearer-1":
                    return self._answer(401, WWW_Authenticate=
                                        f'Bearer realm="http://{registry.host}/token",service="test"')
                if url.path == "/v2/":
                    return self._answer(200)
                parts = url.path.split("/")
                if "uploads" in parts:
                    if self.command == "POST":
                        return self._answer(202, Location=f"/v2/up/blobs/uploads/1?state=x")
                    if registry.fail:
                        return self._answer(registry.fail.pop(0))
                    digest = parse_qs(url.query)["digest"][0]
                    assert _digest(body) == digest
                    registry.blobs[digest] = body
                    return self._answer(201)
                name = parts[-1]
                if parts[-2] == "blobs":
                    if name not in registry.blobs:
                        return self._answer(404)
                    if self.command == "HEAD":
                        return self._answer(200)
                    return self._answer(307, Location=f"http://{registry.cdn}/{name}")
                if self.command == "PUT":
                    kind = self.headers["Content-Type"]
                    registry.manifests[name] = registry.manifests[_digest(body)] = (kind, body)
                    return self._answer(201)
                if name not in registry.manifests:
                    return self._answer(404)
                kind, data = registry.manifests[name]
                return self._answer(200, data, Content_Type=kind)

        return Handler


@pytest.fixture
def pair():
    source, target = Registry(), Registry(password=PASSWORD)
    yield source, target
    source.close()
    target.close()


def _copy(source, target, tag="abc", tags=("abc", "latest"), said=None):
    found = images.find(f"{source.host}/owner/repo/bot", tag, sleep=lambda _s: None)
    images.copy(found, f"{target.host}/project/repo/bot", tags, ("user", PASSWORD),
                say=(said.append if said is not None else lambda _t: None), sleep=lambda _s: None)


def test_an_image_arrives_unchanged_under_every_tag(pair):
    source, target = pair
    manifest = source.add("abc")
    _copy(source, target)
    assert target.manifests["abc"][1] == target.manifests["latest"][1] == manifest      # same digest
    assert target.blobs == source.blobs


def test_what_is_already_there_is_not_uploaded_again(pair):
    source, target = pair
    source.add("abc")
    _copy(source, target)
    target.requests.clear()
    _copy(source, target)
    assert not [r for r in target.requests if "uploads" in r[1]]


def test_the_password_goes_only_to_the_target_token_address(pair):
    source, target = pair
    source.add("abc")
    said: list[str] = []
    _copy(source, target, said=said)
    secret = base64.b64encode(f"user:{PASSWORD}".encode()).decode()
    assert {path for _, path, auth in target.requests if secret in auth} == {"/token"}
    assert not [r for r in source.requests if secret in r[2]]
    assert source.cdn_auth and set(source.cdn_auth) == {""}        # a redirect carries no token away
    assert PASSWORD not in "\n".join(said) and secret not in "\n".join(said)


def test_the_linux_amd64_image_is_taken_from_a_list(pair):
    source, target = pair
    manifest = source.add("one")
    index = json.dumps({"schemaVersion": 2, "mediaType": INDEX_TYPE, "manifests": [
        {"digest": "sha256:" + "0" * 64, "platform": {"os": "linux", "architecture": "arm64"}},
        {"digest": _digest(manifest), "platform": {"os": "linux", "architecture": "amd64"}}]}).encode()
    source.manifests["abc"] = (INDEX_TYPE, index)
    _copy(source, target)
    assert target.manifests["latest"] == (MANIFEST_TYPE, manifest)


def test_a_missing_image_is_reported_before_anything_is_written(pair):
    source, _target = pair
    with pytest.raises(core.Abort) as e:
        images.find(f"{source.host}/owner/repo/bot", "nothing", sleep=lambda _s: None)
    assert "nothing" in str(e.value)


def test_a_damaged_download_is_never_uploaded(pair):
    source, target = pair
    source.add("abc")
    source.corrupt = True
    with pytest.raises(core.Abort):
        _copy(source, target)
    assert target.blobs == {} and "latest" not in target.manifests


@pytest.mark.parametrize("status", [500, 503, 429])
def test_a_passing_failure_is_retried(pair, status):
    source, target = pair
    source.add("abc")
    target.fail = [status, status]
    _copy(source, target)
    assert "latest" in target.manifests


def test_a_lasting_failure_stops_without_the_latest_tag(pair):
    source, target = pair
    source.add("abc")
    target.fail = [500] * 100
    with pytest.raises(core.Abort):
        _copy(source, target)
    assert "latest" not in target.manifests


def test_a_dropped_connection_is_retried():
    calls = []

    def request(*args, **kwargs):
        calls.append(1)
        raise core.NetworkError("connection refused")

    with pytest.raises(core.Abort):
        images.find("ghcr.io/owner/repo/bot", "abc", request=request, sleep=lambda _s: None)
    assert len(calls) == images.ATTEMPTS
