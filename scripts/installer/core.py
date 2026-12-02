"""The common part: questions, resumable steps, secrets, and access to the shell and the network."""

from __future__ import annotations

import getpass
import subprocess
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass

from . import guides

RESUME = "Run the same command again to continue: python3 scripts/setup.py"


class Abort(Exception):
    """The installation cannot go on; the message says why."""


class NetworkError(Exception):
    """A service could not be reached. The message never contains the address: it may hold a key."""


@dataclass
class Result:
    code: int
    out: str = ""
    err: str = ""


@dataclass
class Check:
    status: str                      # "ok" | "invalid" | "no_credit" | "unavailable"
    message: str = ""


@dataclass
class SecretSpec:
    """One secret and the way to get its value: typed (and checked), generated or found."""
    name: str
    help: str = ""
    check: Callable[[str], Check] | None = None
    generate: Callable[[], str] | None = None
    obtain: Callable[..., str] | None = None      # obtain(store)
    guide: str = ""                               # a page of installer/guides.py: step by step, shown under the question


@dataclass
class Step:
    name: str
    title: str
    done: Callable[[], bool]         # asks reality, not a note from an earlier run
    run: Callable[[], None]          # safe to repeat


class UI:
    def __init__(self, input: Callable[[str], str] = input,                      # noqa: A002
                 secret: Callable[[str], str] = getpass.getpass,
                 out: Callable[[str], None] = print) -> None:
        self._input, self._secret, self._out = input, secret, out

    def say(self, text: str) -> None:
        self._out(text)

    def ask(self, prompt: str, default: str | None = None) -> str:
        suffix = f" [{default}]" if default else ""
        return self._input(f"{prompt}{suffix}: ").strip() or (default or "")

    def confirm(self, prompt: str, default: bool = False) -> bool:
        answer = self._input(f"{prompt} {'[Y/n]' if default else '[y/N]'} ").strip().lower()
        return default if not answer else answer in ("y", "yes")

    def secret(self, prompt: str) -> str:
        return self._secret(f"{prompt} (hidden): ").strip()

    def choose(self, prompt: str, options: list[tuple[str, str]], default: str | None = None) -> str:
        self.say(prompt)
        for number, (_, label) in enumerate(options, 1):
            self.say(f"  {number}. {label}")
        keys = [key for key, _ in options]
        shown = str(keys.index(default) + 1) if default in keys else None
        while True:
            answer = self.ask("Number", shown)
            if answer.isdigit() and 1 <= int(answer) <= len(keys):
                return keys[int(answer) - 1]
            self.say("Use a number from the list.")


def run_steps(steps: list[Step], ui: UI, resume: str | None = None) -> None:
    for number, step in enumerate(steps, 1):
        ui.say(f"\n[{number}/{len(steps)}] {step.title}")
        try:
            if step.done():
                ui.say("✔ already done")
                continue
            step.run()
        except (Abort, NetworkError) as e:
            raise Abort(f"Stopped at “{step.title}”: {e}\n{resume or RESUME}") from None
        ui.say("✔ done")


def collect_secret(ui: UI, store, spec: SecretSpec, update: bool = False) -> None:
    """Puts one secret into the cloud's store. A value is never shown, and stored only once it passed
    its check. `update` replaces a stored value (an empty answer then keeps the old one)."""
    if store.has(spec.name) and not update:
        ui.say(f"✔ {spec.name}: already stored")
        return
    if spec.generate:
        store.put(spec.name, spec.generate())
        ui.say(f"✔ {spec.name}: generated and stored")
        return
    ui.say(f"\n{spec.name}: {spec.help}")
    if spec.guide:
        ui.say(guides.lines(spec.guide))
    if spec.obtain:
        store.put(spec.name, spec.obtain(store))
        ui.say(f"✔ {spec.name}: stored")
        return
    while True:
        value = ui.secret(spec.name)
        if not value:
            if update:
                ui.say("skipped")
                return
            ui.say("This value is needed (Ctrl+C stops; you can continue later).")
            continue
        if _passes(ui, spec, value):
            store.put(spec.name, value)
            ui.say(f"✔ {spec.name}: stored")
            return


def _passes(ui: UI, spec: SecretSpec, value: str) -> bool:
    """True: the value is good. False: ask for another one."""
    while spec.check:
        result = spec.check(value)
        if result.status == "ok":
            if result.message:
                ui.say(f"✔ {result.message}")
            return True
        ui.say(f"✘ {result.message or result.status}")
        if result.status == "invalid":
            return False
        if not ui.confirm("Check again?", default=True):
            raise Abort(f"{spec.name} could not be checked and was not stored")
    return True


def http(method: str, url: str, headers: dict | None = None, body: bytes | None = None) -> tuple[int, bytes]:
    request = urllib.request.Request(url, data=body, headers=headers or {}, method=method)
    try:
        with urllib.request.urlopen(request, timeout=30) as response:  # noqa: S310 - fixed https hosts
            return response.status, response.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()
    except (OSError, ValueError) as e:
        raise NetworkError(f"no connection ({type(e).__name__})") from None


def shell(argv: list[str], input: str | None = None, stream: bool = False) -> Result:    # noqa: A002
    """Runs a command. `stream` lets its output through to the terminal (errors are still collected)."""
    try:
        done = subprocess.run(argv, input=input, text=True, check=False,
                              stdout=None if stream else subprocess.PIPE, stderr=subprocess.PIPE)
    except FileNotFoundError:
        return Result(127, err=f"{argv[0]}: command not found")
    return Result(done.returncode, (done.stdout or "").strip(), (done.stderr or "").strip())
