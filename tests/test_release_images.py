"""Ready images: one set per commit, published only from main after the tests.
Written before the code."""

from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
WORKFLOW = yaml.safe_load((ROOT / ".github" / "workflows" / "tests.yml").read_text())


def _job():
    return WORKFLOW["jobs"]["images"]


def _commands():
    return "\n".join(str(s.get("run", "")) + str(s.get("with", "")) for s in _job()["steps"])


def test_images_are_published_only_from_main_after_the_tests():
    assert "pytest" in _job()["needs"]
    condition = _job()["if"]
    assert "push" in condition and "refs/heads/main" in condition


def test_only_the_publishing_job_may_write_packages():
    assert WORKFLOW["permissions"] == {"contents": "read"}
    assert _job()["permissions"] == {"contents": "read", "packages": "write"}
    # The two jobs that publish: the images of a commit, and the `stable` tag of a released version.
    others = [name for name, job in WORKFLOW["jobs"].items() if name not in ("images", "release") and "permissions" in job]
    assert others == []
    assert WORKFLOW["jobs"]["release"]["permissions"] == {"contents": "read", "packages": "write"}


def test_both_images_are_tagged_by_commit_for_cloud_platforms():
    text = _commands()
    for part in ("secondwind/apps/", "Dockerfile", "bot", "collector", "linux/amd64", "github.sha", "latest"):
        assert part in text or part in str(_job()), part


@pytest.mark.parametrize("app", ["bot", "collector"])
def test_every_image_carries_the_license(app):
    assert "LICENSE.md" in (ROOT / "secondwind" / "apps" / app / "Dockerfile").read_text()
    assert "!LICENSE.md" in (ROOT / ".dockerignore").read_text()
