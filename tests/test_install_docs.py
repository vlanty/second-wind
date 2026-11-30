"""The guides describe the one-command install. Written before the code.
(The Russian pages must keep the same shape and commands: test_docs_ru.py.)"""

import re
from pathlib import Path

import pytest

DOCS = Path(__file__).resolve().parent.parent / "docs"


def _code(page: str) -> str:
    return "\n".join(re.findall(r"```.*?```", (DOCS / page).read_text(encoding="utf-8"), flags=re.S))


@pytest.mark.parametrize("page", ["install-gcp.md", "ru/install-gcp.md"])
def test_the_install_is_one_command_without_manual_building(page):
    code = _code(page)
    assert "git clone https://github.com/vlanty/second-wind.git" in code
    assert re.search(r"^python3 scripts/setup\.py\s*$", code, flags=re.M)
    for manual in ("docker build", "docker push", "terraform init", "terraform apply", "setup.py config"):
        assert manual not in code, manual
    assert "getUpdates" not in (DOCS / page).read_text(encoding="utf-8")      # the chat id is found by the wizard


@pytest.mark.parametrize("page", ["operations.md", "ru/operations.md"])
def test_updating_uses_the_ready_images(page):
    code = _code(page)
    assert "git pull" in code and re.search(r"^python3 scripts/setup\.py\s*$", code, flags=re.M)
    assert "docker build" not in code


@pytest.mark.parametrize("page", ["setup.md", "ru/setup.md"])
def test_setup_links_to_the_one_command_guide(page):
    text = (DOCS / page).read_text(encoding="utf-8")
    assert "install-gcp.md" in text and "setup.py" in text


@pytest.mark.parametrize("page", ["install-gcp.md", "ru/install-gcp.md"])
def test_docker_is_not_needed_and_the_picture_is_not_uploaded_by_hand(page):
    text = (DOCS / page).read_text(encoding="utf-8")
    assert "Docker" not in text and "Botpic" not in text


@pytest.mark.parametrize("page", ["setup.md", "ru/setup.md", "install-gcp.md", "ru/install-gcp.md"])
def test_both_models_and_their_keys_are_described(page):
    text = (DOCS / page).read_text(encoding="utf-8")
    assert "OpenAI" in text and "Claude" in text and "second-model.md" in text
    for stale in ("Other AI models are in development", "Other models are in development",
                  "Другие модели ИИ в разработке", "Другие модели в разработке"):
        assert stale not in text, stale


@pytest.mark.parametrize("page", ["operations.md", "ru/operations.md"])
def test_the_openai_key_can_be_renewed(page):
    assert "setup.py secrets --update openai_api_key" in _code(page)
