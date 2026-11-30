"""Fakes for the installer tests: no cloud, no network, no real terminal."""

import json

from installer import core


class FakeUI(core.UI):
    """Answers questions from a script; `said` holds everything the person would see."""

    def __init__(self, answers=(), secrets=(), confirms=()):
        self.answers, self.secret_values, self.confirms = list(answers), list(secrets), list(confirms)
        self.said: list[str] = []
        super().__init__(input=self._input, secret=self._secret, out=self.said.append)

    def _input(self, prompt):
        self.said.append(prompt)
        if "[y/N]" in prompt or "[Y/n]" in prompt:
            assert self.confirms, f"unexpected confirmation: {prompt}"
            answer = self.confirms.pop(0)
            return {True: "y", False: "n", None: ""}[answer]
        assert self.answers, f"unexpected question: {prompt}"
        return self.answers.pop(0)

    def _secret(self, prompt):
        self.said.append(prompt)
        assert self.secret_values, f"unexpected secret prompt: {prompt}"
        return self.secret_values.pop(0)

    @property
    def text(self):
        return "\n".join(map(str, self.said))


class FakeHttp:
    """Replies in order; a reply is (status, body) or an exception to raise."""

    def __init__(self, *replies):
        self.replies, self.calls = list(replies), []

    def __call__(self, method, url, headers=None, body=None):
        self.calls.append({"method": method, "url": url, "headers": headers or {}, "body": body})
        assert self.replies, f"unexpected request: {method}"
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        status, payload = reply
        return status, payload if isinstance(payload, bytes) else json.dumps(payload).encode()


class FakeStore:
    """The cloud's secret store."""

    def __init__(self, **values):
        self.values = dict(values)

    def has(self, name):
        return name in self.values

    def put(self, name, value):
        self.values[name] = value

    def read(self, name):
        return self.values[name]


class FakeShell:
    """Matches a command by the words it contains; the first rule that matches wins.
    A command with no rule fails the test: nothing runs unnoticed."""

    def __init__(self):
        self.rules: list[tuple[tuple[str, ...], list]] = []
        self.calls: list[tuple[list[str], str | None]] = []

    def on(self, *words, out="", code=0, err="", then=()):
        """`then`: further (code, out, err) results for later calls of the same command."""
        if not isinstance(out, str):
            out = json.dumps(out)
        self.rules.append((words, [core.Result(code, out, err), *[core.Result(*t) for t in then]]))
        return self

    @staticmethod
    def _line(argv):
        # Folder arguments are left out: a test's temporary folder is named after the test.
        return " ".join(a for i, a in enumerate(argv)
                        if not a.startswith("-chdir=") and (i == 0 or argv[i - 1] != "-C"))

    def __call__(self, argv, input=None, stream=False):
        self.calls.append((list(argv), input))
        line = self._line(argv)
        for words, results in self.rules:
            if all(w in line for w in words):
                return results.pop(0) if len(results) > 1 else results[0]
        raise AssertionError(f"unexpected command: {line}")

    def ran(self, *words):
        return [line for line in (self._line(a) for a, _ in self.calls) if all(w in line for w in words)]
