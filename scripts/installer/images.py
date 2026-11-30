"""Copies a published container image from one registry to another over the registry web API
(OCI distribution), so nothing has to be installed for it.

Blobs already in the target are skipped, every download is checked against its digest, and the
manifest is written last and unchanged, so the copy has the same digest as the original."""

from __future__ import annotations

import base64
import hashlib
import http.client
import json
import re
import shutil
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass

from . import core

ATTEMPTS = 5
INDEX_TYPES = ("application/vnd.oci.image.index.v1+json",
               "application/vnd.docker.distribution.manifest.list.v2+json")
MANIFEST_TYPES = ("application/vnd.oci.image.manifest.v1+json",
                  "application/vnd.docker.distribution.manifest.v2+json")


@dataclass
class Reply:
    status: int
    headers: dict
    body: bytes = b""


def request(method: str, url: str, headers: dict | None = None, body=None, sink=None) -> Reply:
    """One web request. `body` is bytes or an open file; a successful download goes into `sink`."""
    headers = dict(headers or {})
    token = headers.pop("Authorization", None)
    ask = urllib.request.Request(url, data=body, headers=headers, method=method)
    if token:
        ask.add_unredirected_header("Authorization", token)      # a redirect must not carry it elsewhere
    try:
        with urllib.request.urlopen(ask, timeout=120) as response:  # noqa: S310 - registry addresses
            found = {k.lower(): v for k, v in response.headers.items()}
            if sink is None:
                return Reply(response.status, found, response.read())
            shutil.copyfileobj(response, sink)
            return Reply(response.status, found)
    except urllib.error.HTTPError as e:
        return Reply(e.code, {k.lower(): v for k, v in e.headers.items()}, e.read())
    except (OSError, http.client.HTTPException) as e:
        reason = getattr(e, "reason", e)
        raise core.NetworkError(f"no connection ({type(reason).__name__})") from None


class _Passing(Exception):
    """A failure worth another try."""


def _unexpected(what: str, reply: Reply) -> Exception:
    text = f"{what}: HTTP {reply.status}"
    if reply.status in (401, 408, 429) or reply.status >= 500:
        return _Passing(text)
    return core.Abort(f"{text} {reply.body[:300].decode(errors='replace')}".strip())


class _Repository:
    def __init__(self, name: str, actions: str, credentials: tuple[str, str] | None, send) -> None:
        self.name, self.actions, self.credentials, self._send = name, actions, credentials, send
        self.host, _, self.path = name.partition("/")
        scheme = "http" if self.host.startswith(("127.0.0.1", "localhost")) else "https"
        self.base = f"{scheme}://{self.host}"
        self._authorization: str | None = None
        self._ready = False

    def url(self, rest: str) -> str:
        return f"{self.base}/v2/{self.path}/{rest}"

    def _authorize(self) -> None:
        """The registry says where to get a token; a password is sent only to the registry itself."""
        first = self._send("GET", f"{self.base}/v2/", {}, None)
        if first.status == 200:
            return
        challenge = dict(re.findall(r'(\w+)="([^"]*)"', first.headers.get("www-authenticate", "")))
        if first.status != 401 or "realm" not in challenge:
            raise _unexpected(f"{self.host} did not answer as a registry", first)
        query = {"scope": f"repository:{self.path}:{self.actions}"}
        if "service" in challenge:
            query["service"] = challenge["service"]
        headers = {}
        if self.credentials:
            if urllib.parse.urlsplit(challenge["realm"]).netloc != self.host:
                raise core.Abort(f"{self.host} asks for the password to be sent to another server")
            headers["Authorization"] = "Basic " + base64.b64encode(":".join(self.credentials).encode()).decode()
        reply = self._send("GET", f"{challenge['realm']}?{urllib.parse.urlencode(query)}", headers, None)
        if reply.status != 200:
            if reply.status in (401, 403):
                raise core.Abort(f"{self.host} refused access to {self.path} (HTTP {reply.status})")
            raise _unexpected(f"{self.host} gave no token", reply)
        data = json.loads(reply.body)
        self._authorization = "Bearer " + (data.get("token") or data.get("access_token", ""))

    def send(self, method: str, url: str, headers: dict | None = None, body=None, **kw) -> Reply:
        if not self._ready:
            self._authorize()
            self._ready = True
        headers = dict(headers or {})
        if self._authorization and urllib.parse.urlsplit(url).netloc == self.host:
            headers["Authorization"] = self._authorization
        reply = self._send(method, url, headers, body, **kw)
        if reply.status == 401:          # the token ran out: get a new one on the next try
            self._ready, self._authorization = False, None
        return reply


@dataclass
class Image:
    source: _Repository
    media_type: str
    manifest: bytes
    blobs: list[str]


def _retry(action: Callable, say: Callable[[str], None], sleep: Callable[[float], None]):
    for attempt in range(1, ATTEMPTS + 1):
        try:
            return action()
        except (core.NetworkError, _Passing) as e:
            if attempt == ATTEMPTS:
                raise core.Abort(f"{e} (after {ATTEMPTS} attempts)") from None
            say(f"{e}; trying again")
            sleep(2 ** attempt)


def find(source: str, tag: str, request=request, sleep=time.sleep) -> Image:
    """The linux/amd64 image `source:tag`; stops if there is none."""
    repository = _Repository(source, "pull", None, request)
    accept = {"Accept": ", ".join(MANIFEST_TYPES + INDEX_TYPES)}

    def manifest(reference: str) -> tuple[str, bytes, dict]:
        reply = repository.send("GET", repository.url(f"manifests/{reference}"), accept)
        if reply.status == 404:
            raise core.Abort(f"there is no image {source}:{reference}")
        if reply.status != 200:
            raise _unexpected(f"cannot read {source}:{reference}", reply)
        if reference.startswith("sha256:") and "sha256:" + hashlib.sha256(reply.body).hexdigest() != reference:
            raise _Passing(f"{source}: the image description arrived damaged")
        data = json.loads(reply.body)
        return data.get("mediaType") or reply.headers.get("content-type", ""), reply.body, data

    def look() -> Image:
        kind, raw, data = manifest(tag)
        if kind in INDEX_TYPES:
            digest = next((m["digest"] for m in data.get("manifests", [])
                           if m.get("platform", {}).get("os") == "linux"
                           and m.get("platform", {}).get("architecture") == "amd64"), None)
            if not digest:
                raise core.Abort(f"{source}:{tag} has no linux/amd64 image")
            kind, raw, data = manifest(digest)
        blobs = [data["config"]["digest"], *(layer["digest"] for layer in data["layers"])]
        return Image(repository, kind, raw, list(dict.fromkeys(blobs)))

    return _retry(look, lambda _text: None, sleep)


def _copy_blob(source: _Repository, target: _Repository, digest: str) -> None:
    there = target.send("HEAD", target.url(f"blobs/{digest}"))
    if there.status == 200:
        return
    if there.status != 404:
        raise _unexpected(f"cannot look into {target.name}", there)
    with tempfile.TemporaryFile() as file:
        got = source.send("GET", source.url(f"blobs/{digest}"), sink=file)
        if got.status != 200:
            raise _unexpected(f"cannot download from {source.name}", got)
        file.seek(0)
        checksum = hashlib.sha256()
        while chunk := file.read(1 << 20):
            checksum.update(chunk)
        if "sha256:" + checksum.hexdigest() != digest:
            raise _Passing(f"a download from {source.name} arrived damaged")
        size = file.tell()
        file.seek(0)
        started = target.send("POST", target.url("blobs/uploads/"), {"Content-Length": "0"}, b"")
        if started.status != 202 or "location" not in started.headers:
            raise _unexpected(f"cannot upload to {target.name}", started)
        where = urllib.parse.urljoin(target.base, started.headers["location"])
        where += ("&" if "?" in where else "?") + urllib.parse.urlencode({"digest": digest})
        stored = target.send("PUT", where, {"Content-Type": "application/octet-stream",
                                            "Content-Length": str(size)}, file)
        if stored.status not in (201, 204):
            raise _unexpected(f"cannot upload to {target.name}", stored)


def copy(image: Image, target: str, tags: tuple, credentials: tuple[str, str],
         say: Callable[[str], None] = print, request=request, sleep=time.sleep) -> None:
    repository = _Repository(target, "pull,push", credentials, request)
    for number, digest in enumerate(image.blobs, 1):
        say(f"  {repository.path.rsplit('/', 1)[-1]}: part {number}/{len(image.blobs)}")
        _retry(lambda d=digest: _copy_blob(image.source, repository, d), say, sleep)

    def name(tag: str) -> None:
        reply = repository.send("PUT", repository.url(f"manifests/{tag}"),
                                {"Content-Type": image.media_type}, image.manifest)
        if reply.status not in (200, 201):
            raise _unexpected(f"cannot tag the image in {target}", reply)

    for tag in tags:
        _retry(lambda t=tag: name(t), say, sleep)
