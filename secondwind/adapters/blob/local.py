"""Raw files in a folder on the server's disk (the VPS install), in place of a Cloud Storage bucket.

`LocalBucket` has the small part of the GCS bucket interface that `RawStore` uses, so the
collector stores files the same way everywhere: <root>/users/<user_id>/<path>, referenced by
`file://` URLs.
"""

from __future__ import annotations

import os
from pathlib import Path


class _Blob:
    def __init__(self, bucket: "LocalBucket", path: str) -> None:
        self.path = bucket.resolve(path)

    def upload_from_string(self, content: bytes | str, content_type: str | None = None) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        data = content.encode() if isinstance(content, str) else content
        tmp = self.path.with_name(f".{self.path.name}.part")
        tmp.write_bytes(data)
        os.replace(tmp, self.path)                     # never a half-written file under the real name


class LocalBucket:
    def __init__(self, root: str | Path) -> None:
        self.root = Path(root)
        self.name = str(self.root)

    def resolve(self, path: str) -> Path:
        """The file for `path`; a path that would leave the folder is refused."""
        target = (self.root / path).resolve()
        if path.startswith("/") or not target.is_relative_to(self.root.resolve()):
            raise ValueError(f"path outside the raw folder: {path!r}")
        return target

    def blob(self, path: str) -> _Blob:
        return _Blob(self, path)

    def ref(self, path: str) -> str:
        return (self.root / path).as_uri() if self.root.is_absolute() else self.resolve(path).as_uri()
