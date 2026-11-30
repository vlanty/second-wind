"""Both images run as an unprivileged user, and the bot's matplotlib cache is built for that user."""

import re
from pathlib import Path

import pytest

APPS = Path(__file__).resolve().parent.parent / "secondwind" / "apps"


@pytest.mark.parametrize("app", ["bot", "collector"])
def test_image_runs_as_non_root(app):
    text = (APPS / app / "Dockerfile").read_text()
    users = re.findall(r"^USER\s+(\S+)", text, re.M)
    assert users and users[-1] not in ("root", "0")
    # COPY without --chown writes root-owned files: the process cannot change its own code.
    assert "--chown" not in text


def test_bot_font_cache_is_built_as_the_runtime_user():
    text = (APPS / "bot" / "Dockerfile").read_text()
    assert text.index("USER ") < text.index("import matplotlib")
