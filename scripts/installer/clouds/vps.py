"""Your own server: the keys and settings go into a `.env` file next to a `compose.yml`, and Docker Compose
runs the programs (deploy/vps/compose.yml). This module only writes those files; `install.sh` starts Docker.

Nothing about the database is asked: the installer makes up its password and the owner's id once, and a
second run keeps them. Every action is safe to repeat.
"""

from __future__ import annotations

import os
import re
import secrets
import uuid
from collections.abc import Callable
from pathlib import Path

from .. import core
from ..models import MODELS
from ..sources import SOURCES

SECRETS_FILE = ".env"
FILES = {"compose.yml": 0o644, "second-wind": 0o755}        # copied from deploy/vps/ beside the keys
SAFE = re.compile(r"^[A-Za-z0-9_@%+=:,./-]*$")
# `.env` files are read by Docker Compose too: it takes a single-quoted value literally.
UNSTORABLE = re.compile(r"[\n\r\0']")


class EnvFile:
    """`KEY=value` lines. A change keeps every other line, comments and their order, and is written whole or not at all."""

    def __init__(self, path: Path) -> None:
        self.path = Path(path)

    def _lines(self) -> list[str]:
        try:
            return self.path.read_text(encoding="utf-8").splitlines()
        except FileNotFoundError:
            return []

    @staticmethod
    def _parse(line: str) -> tuple[str, str] | None:
        if not line or line.lstrip().startswith("#") or "=" not in line:
            return None
        key, value = line.split("=", 1)
        if len(value) >= 2 and value[0] == value[-1] == "'":
            value = value[1:-1]
        return key.strip(), value

    def read(self, key: str) -> str:
        found = ""
        for line in self._lines():
            parsed = self._parse(line)
            if parsed and parsed[0] == key:
                found = parsed[1]
        return found

    def has(self, key: str) -> bool:
        return bool(self.read(key))

    def put(self, key: str, value: str) -> None:
        if UNSTORABLE.search(value):
            raise core.Abort(f"{key}: this value has a character that cannot be stored in the settings file "
                             "(a line break or an apostrophe). Check that you copied it whole.")
        text = value if SAFE.match(value) else f"'{value}'"
        lines, done = [], False
        for line in self._lines():
            parsed = self._parse(line)
            if parsed and parsed[0] == key:
                if not done:
                    lines.append(f"{key}={text}")
                done = True
                continue
            lines.append(line)
        if not done:
            lines.append(f"{key}={text}")
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_name(f"{self.path.name}.tmp")
        try:
            fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write("\n".join(lines) + "\n")
            os.replace(tmp, self.path)
        except BaseException:
            tmp.unlink(missing_ok=True)
            raise


class _Secrets:
    """The installer's names (`anthropic_api_key`) are the environment names in capitals."""

    def __init__(self, env: EnvFile) -> None:
        self.env = env

    def has(self, name: str) -> bool:
        return self.env.has(name.upper())

    def put(self, name: str, value: str) -> None:
        self.env.put(name.upper(), value)

    def read(self, name: str) -> str:
        return self.env.read(name.upper())


class VPS:
    TITLE = "Your own server"
    STEPS = ("settings", "keys", "avatar")               # the programs are started by install.sh, not here
    POLLING = True                                       # no webhook: the bot fetches its messages
    RESUME = "Run the same command again to continue (the one you started the installation with)."
    DONE = "Your settings are saved."

    def __init__(self, ui: core.UI | None = None, root: Path | None = None, directory: Path | None = None,
                 **_ignored) -> None:
        self.ui = ui or core.UI()
        self.root = Path(root or Path(__file__).resolve().parents[3])
        self.directory = Path(directory or Path.home() / "second-wind")
        self.env = EnvFile(self.directory / SECRETS_FILE)
        self.secrets = _Secrets(self.env)

    # ---------- the folder ----------
    def preflight(self) -> None:
        if self.directory.exists() and not self.directory.is_dir():
            raise core.Abort(f"{self.directory} is not a folder")
        self.directory.mkdir(parents=True, exist_ok=True)
        os.chmod(self.directory, 0o700)                  # it holds the keys and a copy of your health data
        if self.env.path.exists():
            os.chmod(self.env.path, 0o600)
        self.ui.say(f"✔ the installation lives in {self.directory}")

    # ---------- settings ----------
    def settings_done(self) -> bool:
        return all(self.env.has(k) for k in ("POSTGRES_PASSWORD", "OWNER_USER_ID", "LLM_VENDORS", "DATA_SOURCES"))

    def llm_vendors(self) -> list[str]:
        """The AI models of this installation (the first one answers); Claude when nothing says otherwise."""
        raw = self.env.read("LLM_VENDORS")
        if not raw:
            return ["claude"]
        vendors = [v.strip() for v in raw.split(",") if v.strip()]
        if not vendors or len(set(vendors)) != len(vendors) or not set(vendors) <= set(MODELS):
            raise core.Abort(f"LLM_VENDORS must list different values from {', '.join(MODELS)}; fix it in "
                             f"{self.env.path}")
        return vendors

    def settings(self, choose_models: Callable[[], list[str]] | None = None) -> None:
        """Makes up what the database needs and asks which model answers; whatever is already there stays."""
        if self.settings_done():
            self.ui.say("The settings exist: left as they are")
            return
        if not self.env.has("LLM_VENDORS"):
            self.env.put("LLM_VENDORS", ",".join(choose_models() if choose_models else ["claude"]))
        if not self.env.has("DATA_SOURCES"):
            self.env.put("DATA_SOURCES", ",".join(SOURCES))
        if not self.env.has("POSTGRES_PASSWORD"):
            self.env.put("POSTGRES_PASSWORD", secrets.token_hex(24))       # hex: safe inside a database address
        if not self.env.has("OWNER_USER_ID"):
            self.env.put("OWNER_USER_ID", str(uuid.uuid4()))               # never changes: all data is stored under it
        self.refresh_files()

    # ---------- files of the programs ----------
    def refresh_files(self) -> None:
        """compose.yml and the `second-wind` command of this version, written beside the keys."""
        for name, mode in FILES.items():
            source = (self.root / "deploy" / "vps" / name).read_bytes()
            target = self.directory / name
            if target.exists() and target.read_bytes() == source and (target.stat().st_mode & 0o777) == mode:
                continue
            tmp = target.with_name(f".{name}.tmp")
            tmp.write_bytes(source)
            os.chmod(tmp, mode)
            os.replace(tmp, target)

    def refresh(self) -> None:
        """Takes the files of a newer version; the keys and settings are not touched."""
        if not self.env.path.exists():
            raise core.Abort(f"no installation in {self.directory} (there is no {SECRETS_FILE} file there)")
        self.refresh_files()
        self.ui.say("✔ the files of this version are in place")
