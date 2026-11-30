"""The Google Cloud module: nothing is created twice, an existing install is not damaged,
every change to the person's account is confirmed. Written before the code."""

import hashlib
import io
import json
import re
import zipfile
from pathlib import Path

import pytest

from installer import core
from installer.clouds import gcp
from installer_fakes import FakeShell, FakeUI

REPO = Path(__file__).resolve().parent.parent
OWNER = "0b7e2c1a-1111-2222-3333-444455556666"
SHA = "a" * 40
BASE = "europe-west3-docker.pkg.dev/my-project/fitness-ai"
TFVARS = f'''gcp_project_id = "my-project"
gcp_region     = "europe-west3"
data_sources   = ["garmin"]
sync_schedule  = "15 */4 * * *"
owner_user_id  = "{OWNER}"
bot_language   = "ru"
bot_models     = {{ chat = "some-model" }}
retired_secrets = ["old_key"]
'''


def _cloud(tmp_path, shell, ui=None, tfvars=None, **kw):
    (tmp_path / "terraform").mkdir(exist_ok=True)
    if tfvars:
        (tmp_path / "terraform" / "terraform.tfvars").write_text(tfvars)
    return gcp.GCP(shell, ui or FakeUI(), tmp_path, home=tmp_path / "home", sleep=lambda _s: None, **kw)


def _tfvars(tmp_path):
    return tmp_path / "terraform" / "terraform.tfvars"


# ---- preflight ----

def test_without_a_google_sign_in_it_stops(tmp_path):
    shell = FakeShell().on("auth list", out="")
    with pytest.raises(core.Abort) as e:
        _cloud(tmp_path, shell).preflight()
    assert "gcloud auth login" in str(e.value)


def test_an_installed_terraform_is_used(tmp_path):
    shell = FakeShell().on("terraform", "version", out={"terraform_version": "1.9.0"})
    _cloud(tmp_path, shell).ensure_terraform()
    assert len(shell.calls) == 1


def _terraform_zip():
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("terraform", "#!/bin/sh\n")
    return buf.getvalue()


def _no_terraform():
    return FakeShell().on("terraform", "version", code=127)


def test_terraform_is_downloaded_only_with_permission(tmp_path):
    def fetch(url):
        raise AssertionError("downloaded without permission")
    with pytest.raises(core.Abort):
        _cloud(tmp_path, _no_terraform(), FakeUI(confirms=[False]), fetch=fetch).ensure_terraform()


@pytest.mark.parametrize("good", [True, False])
def test_the_downloaded_terraform_is_checked(tmp_path, monkeypatch, good):
    data, urls = _terraform_zip(), []
    digest = hashlib.sha256(data).hexdigest() if good else "0" * 64
    monkeypatch.setattr(gcp, "terraform_platform", lambda: "linux_amd64")
    monkeypatch.setitem(gcp.TERRAFORM_SHA256, "linux_amd64", digest)

    def fetch(url):
        urls.append(url)
        return data

    cloud = _cloud(tmp_path, _no_terraform(), FakeUI(confirms=[True]), fetch=fetch)
    binary = tmp_path / "home" / ".second-wind" / "bin" / "terraform"
    if good:
        cloud.ensure_terraform()
        assert binary.exists() and binary.stat().st_mode & 0o100
        assert urls[0].startswith("https://releases.hashicorp.com/terraform/")
        assert gcp.TERRAFORM_VERSION in urls[0]
    else:
        with pytest.raises(core.Abort):
            cloud.ensure_terraform()
        assert not binary.exists()


def test_checksums_are_pinned_for_cloud_shell():
    assert re.fullmatch(r"[0-9a-f]{64}", gcp.TERRAFORM_SHA256["linux_amd64"])


# ---- project and billing ----

def test_a_new_project_is_created_after_confirmation(tmp_path):
    shell = (FakeShell().on("config get-value", out="").on("projects list", out=[])
             .on("projects create"))
    ui = FakeUI(answers=["Bad ID!", "my-project"], confirms=[True])
    assert _cloud(tmp_path, shell, ui).choose_project() == "my-project"
    assert shell.ran("projects create", "my-project") and not shell.ran("Bad ID")


def test_declining_creates_no_project(tmp_path):
    shell = FakeShell().on("config get-value", out="").on("projects list", out=[])
    with pytest.raises(core.Abort):
        _cloud(tmp_path, shell, FakeUI(answers=["my-project"], confirms=[False])).choose_project()
    assert not shell.ran("projects create")


def test_an_existing_project_can_be_chosen(tmp_path):
    shell = (FakeShell().on("config get-value", out="")
             .on("projects list", out=[{"projectId": "other"}, {"projectId": "my-project"}]))
    assert _cloud(tmp_path, shell, FakeUI(answers=["2"])).choose_project() == "my-project"
    assert not shell.ran("projects create")


def _billing(enabled=False, accounts=({"name": "billingAccounts/AAA-111", "displayName": "Card"},)):
    return (FakeShell().on("services enable")
            .on("billing projects describe", out={"billingEnabled": enabled})
            .on("billing accounts list", out=list(accounts)).on("billing projects link"))


def test_enabled_billing_is_left_alone(tmp_path):
    shell = _billing(enabled=True)
    _cloud(tmp_path, shell).ensure_billing("my-project")
    assert not shell.ran("projects link")


def test_billing_is_linked_after_confirmation(tmp_path):
    shell = _billing()
    _cloud(tmp_path, shell, FakeUI(confirms=[True])).ensure_billing("my-project")
    assert shell.ran("billing projects link", "my-project", "AAA-111")


def test_declined_billing_stops(tmp_path):
    shell = _billing()
    with pytest.raises(core.Abort):
        _cloud(tmp_path, shell, FakeUI(confirms=[False])).ensure_billing("my-project")
    assert not shell.ran("projects link")


def test_without_a_billing_account_it_says_where_to_create_one(tmp_path):
    with pytest.raises(core.Abort) as e:
        _cloud(tmp_path, _billing(accounts=())).ensure_billing("my-project")
    assert "console.cloud.google.com/billing" in str(e.value)


# ---- settings ----

def test_existing_settings_are_never_rewritten(tmp_path):
    cloud = _cloud(tmp_path, FakeShell(), tfvars=TFVARS)
    assert cloud.settings_done()
    assert (cloud.project, cloud.region) == ("my-project", "europe-west3")
    assert _tfvars(tmp_path).read_text() == TFVARS


def _new_project_shell():
    return (_billing(enabled=True).on("config get-value", out="my-project")
            .on("projects list", out=[{"projectId": "my-project"}]))


def test_a_new_install_gets_a_new_owner_id(tmp_path):
    shell = _new_project_shell().on("run services list", out=[])
    cloud = _cloud(tmp_path, shell, FakeUI(answers=["", "", ""]))      # project, region, schedule: defaults
    assert not cloud.settings_done()
    cloud.settings()
    text = _tfvars(tmp_path).read_text()
    assert 'gcp_project_id = "my-project"' in text and "europe-west3" in text
    assert re.search(r'owner_user_id\s*=\s*"[0-9a-f-]{36}"', text)
    assert cloud.settings_done()


def test_a_disabled_run_api_means_a_new_install(tmp_path):
    shell = _new_project_shell().on("run services list", code=1,
                                    err="Cloud Run Admin API has not been used in project my-project before")
    _cloud(tmp_path, shell, FakeUI(answers=["", "", ""])).settings()
    assert _tfvars(tmp_path).exists()


def test_lost_settings_are_recovered_from_the_running_bot(tmp_path):
    env = {"OWNER_USER_ID": OWNER, "DATA_SOURCES": "garmin", "BOT_LANGUAGE": "ru", "MODEL_CHAT": "some-model"}
    service = {"metadata": {"name": "fitness-bot", "labels": {"cloud.googleapis.com/location": "us-central1"}},
               "spec": {"template": {"spec": {"containers": [
                   {"env": [{"name": k, "value": v} for k, v in env.items()]}]}}}}
    shell = (_new_project_shell().on("run services list", out=[service])
             .on("scheduler jobs describe", out={"schedule": "0 1 * * *"}))
    _cloud(tmp_path, shell, FakeUI(answers=[""])).settings()          # only the project is asked
    text = _tfvars(tmp_path).read_text()
    for part in (OWNER, '"us-central1"', '"0 1 * * *"', 'bot_language', 'chat = "some-model"', '["garmin"]'):
        assert part in text, part


@pytest.mark.parametrize("shell", [
    lambda: _new_project_shell().on("run services list", code=1, err="PERMISSION_DENIED"),
    lambda: _new_project_shell().on("run services list", out=[
        {"metadata": {"name": "fitness-bot", "labels": {"cloud.googleapis.com/location": "us-central1"}},
         "spec": {"template": {"spec": {"containers": [{"env": []}]}}}}]),
])
def test_an_unknown_state_never_gets_a_new_owner_id(tmp_path, shell):
    with pytest.raises(core.Abort):
        _cloud(tmp_path, shell(), FakeUI(answers=[""])).settings()
    assert not _tfvars(tmp_path).exists()


# ---- Terraform ----

def _tf(plan_code=2, actions=("create",), apply=((0, "", ""),)):
    changes = {"resource_changes": [{"address": "x.y", "change": {"actions": list(actions)}}]}
    return (FakeShell().on("storage buckets describe").on("services enable")
            .on("terraform", "init").on("terraform", "plan", code=plan_code)
            .on("terraform", "show", out=changes)
            .on("terraform", "apply", code=apply[0][0], err=apply[0][2], then=apply[1:]))


def test_nothing_to_change_asks_nothing_and_applies_nothing(tmp_path):
    shell = _tf(plan_code=0)
    _cloud(tmp_path, shell, tfvars=TFVARS).apply()
    assert not shell.ran("terraform", "apply")


def test_changes_are_applied_from_the_shown_plan(tmp_path):
    shell = _tf()
    _cloud(tmp_path, shell, FakeUI(confirms=[True]), tfvars=TFVARS).apply()
    plan = shell.ran("terraform", "plan")[0]
    out = re.search(r"-out=(\S+)", plan).group(1)
    assert shell.ran("terraform", "apply")[0].endswith(out)


@pytest.mark.parametrize("actions", [("delete",), ("delete", "create")])
def test_removing_anything_is_refused_by_default(tmp_path, actions):
    shell, ui = _tf(actions=actions), FakeUI(confirms=[None])       # just Enter
    with pytest.raises(core.Abort):
        _cloud(tmp_path, shell, ui, tfvars=TFVARS).apply()
    assert not shell.ran("terraform", "apply") and "x.y" in ui.text and "[y/N]" in ui.text


def test_a_declined_plan_is_not_applied(tmp_path):
    shell = _tf()
    with pytest.raises(core.Abort):
        _cloud(tmp_path, shell, FakeUI(confirms=[False]), tfvars=TFVARS).apply()
    assert not shell.ran("terraform", "apply")


def test_a_just_enabled_api_is_waited_for(tmp_path):
    shell = _tf(apply=((1, "", "Error 403: SERVICE_DISABLED"), (0, "", "")))
    _cloud(tmp_path, shell, FakeUI(confirms=[True, True]), tfvars=TFVARS).apply()
    assert len(shell.ran("terraform", "apply")) == 2 and len(shell.ran("terraform", "plan")) == 2


def test_another_error_is_not_retried(tmp_path):
    shell = _tf(apply=((1, "", "Error: quota exceeded"),))
    with pytest.raises(core.Abort) as e:
        _cloud(tmp_path, shell, FakeUI(confirms=[True]), tfvars=TFVARS).apply()
    assert "quota" in str(e.value) and len(shell.ran("terraform", "apply")) == 1


def test_the_base_is_only_the_apis_the_registry_and_empty_secrets(tmp_path):
    shell = _tf()
    _cloud(tmp_path, shell, FakeUI(confirms=[True]), tfvars=TFVARS).prepare_base()
    plan = shell.ran("terraform", "plan")[0]
    assert sorted(re.findall(r"-target=(\S+)", plan)) == [
        "google_artifact_registry_repository.repo", "google_project_service.apis", "module.secrets"]
    assert not shell.ran("storage buckets create")                    # the bucket was already there


def test_a_missing_state_bucket_is_created_private_and_versioned(tmp_path):
    shell = (FakeShell().on("storage buckets describe", code=1, err="not found: 404")
             .on("storage buckets create").on("storage buckets update"))
    shell.on("services enable").on("terraform", "init").on("terraform", "plan", code=0)
    _cloud(tmp_path, shell, FakeUI(confirms=[True]), tfvars=TFVARS).prepare_base()
    assert shell.ran("buckets create", "gs://my-project-tfstate", "--public-access-prevention")
    assert shell.ran("buckets update", "--versioning")


# ---- secrets ----

def test_a_secret_goes_through_stdin(tmp_path):
    shell = FakeShell().on("secrets versions add")
    _cloud(tmp_path, shell, tfvars=TFVARS).secrets.put("telegram_bot_token", "VERY-SECRET")
    argv, stdin = shell.calls[0]
    assert stdin == "VERY-SECRET" and "VERY-SECRET" not in " ".join(argv)


@pytest.mark.parametrize("out, expected", [("1", True), ("", False)])
def test_a_secret_counts_only_with_an_enabled_version(tmp_path, out, expected):
    shell = FakeShell().on("secrets versions list", "state:enabled", out=out)
    assert _cloud(tmp_path, shell, tfvars=TFVARS).secrets.has("k") is expected


def test_a_failed_lookup_is_not_read_as_no_value(tmp_path):
    shell = FakeShell().on("secrets versions list", code=1, err="PERMISSION_DENIED")
    with pytest.raises(core.Abort):
        _cloud(tmp_path, shell, tfvars=TFVARS).secrets.has("k")


# ---- images ----

def _digest(d):
    return {"image_summary": {"digest": f"sha256:{d}"}}


def _service(running):
    return (({"status": {"latestReadyRevisionName": "fitness-bot-1"}}),
            {"status": {"imageDigest": f"{BASE}/bot@sha256:{running}"}})


def _images_shell(running=None):
    shell = (FakeShell().on("rev-parse", out=SHA).on("auth print-access-token", out="ACCESS-TOKEN"))
    if running is None:
        shell.on("run services describe", code=1, err="Cannot find service [fitness-bot]")
    else:
        service, revision = _service(running)
        shell.on("run services describe", out=service).on("run revisions describe", out=revision)
    return shell


class FakeTransfer:
    def __init__(self, missing=False):
        self.missing, self.found, self.copied = missing, [], []

    def find(self, source, tag):
        if self.missing:
            raise core.Abort("no such image")
        self.found.append(f"{source}:{tag}")
        return source

    def copy(self, image, target, tags, credentials, say):
        self.copied.append((image, target, tuple(tags), credentials))


def test_the_images_of_this_commit_are_copied_without_docker(tmp_path):
    shell, transfer, ui = _images_shell(), FakeTransfer(), FakeUI()
    _cloud(tmp_path, shell, ui, tfvars=TFVARS, transfer=transfer).deliver_images()
    source = "ghcr.io/vlanty/second-wind"
    assert transfer.found == [f"{source}/collector:{SHA}", f"{source}/bot:{SHA}"]
    assert [c[:3] for c in transfer.copied] == [
        (f"{source}/{app}", f"{BASE}/{app}", (SHA, "latest")) for app in ("collector", "bot")]
    assert {c[3] for c in transfer.copied} == {("oauth2accesstoken", "ACCESS-TOKEN")}
    assert not shell.ran("docker")
    assert "ACCESS-TOKEN" not in ui.text and not any("ACCESS-TOKEN" in " ".join(a) for a, _ in shell.calls)


def test_a_fork_can_point_at_its_own_images(tmp_path, monkeypatch):
    monkeypatch.setenv("SECONDWIND_IMAGES", "ghcr.io/someone/fork")
    transfer = FakeTransfer()
    _cloud(tmp_path, _images_shell(), tfvars=TFVARS, transfer=transfer).deliver_images()
    assert f"ghcr.io/someone/fork/bot:{SHA}" in transfer.found


def test_a_commit_without_published_images_stops_before_any_copy(tmp_path):
    transfer = FakeTransfer(missing=True)
    with pytest.raises(core.Abort) as e:
        _cloud(tmp_path, _images_shell(), tfvars=TFVARS, transfer=transfer).deliver_images()
    assert SHA[:7] in str(e.value) and transfer.copied == []


def test_a_running_install_is_updated_only_with_permission(tmp_path):
    transfer = FakeTransfer()
    _cloud(tmp_path, _images_shell(running="old"), FakeUI(confirms=[None]), tfvars=TFVARS,
           transfer=transfer).deliver_images()
    assert transfer.copied == []


@pytest.mark.parametrize("latest, done", [("new", True), ("old", False)])
def test_images_are_done_when_latest_is_this_commit(tmp_path, latest, done):
    shell = (FakeShell().on("rev-parse", out=SHA).on(f":{SHA}", out=_digest("new"))
             .on(":latest", out=_digest(latest)))
    assert _cloud(tmp_path, shell, tfvars=TFVARS).images_done() is done


@pytest.mark.parametrize("running, updated", [("old", True), ("new", False)])
def test_cloud_run_is_moved_to_the_new_image(tmp_path, running, updated):
    service, revision = _service(running)
    shell = (_tf(plan_code=0).on("run services describe", out=service).on("run revisions describe", out=revision)
             .on("images describe", out=_digest("new")).on("run jobs update").on("run services update"))
    _cloud(tmp_path, shell, tfvars=TFVARS).deploy()
    assert bool(shell.ran("run jobs update", f"{BASE}/collector:latest")) is updated
    assert bool(shell.ran("run services update", f"{BASE}/bot:latest")) is updated
    if updated:   # the bot is the marker of a finished update, so it goes last
        lines = [" ".join(a) for a, _ in shell.calls]
        assert lines.index(shell.ran("run jobs update")[0]) < lines.index(shell.ran("run services update")[0])


# ---- first sync ----

@pytest.mark.parametrize("executions, done", [([], False), ([{"status": {"failedCount": 1}}], False),
                                              ([{"status": {"succeededCount": 1}}], True)])
def test_the_first_sync_is_done_after_one_successful_run(tmp_path, executions, done):
    shell = FakeShell().on("jobs executions list", out=executions)
    assert _cloud(tmp_path, shell, tfvars=TFVARS).first_sync_done() is done


def _execution(name="run-1", finished=False, ok=False):
    status = {"completionTime": "2026-01-01T00:00:00Z"} if finished else {"runningCount": 1}
    if finished:
        status["succeededCount" if ok else "failedCount"] = 1
    return {"metadata": {"name": name}, "status": status}


def _running_then(*later):
    return FakeShell().on("jobs executions list", out=[_execution()],
                          then=[(0, json.dumps(runs), "") for runs in later])


def test_a_load_already_running_is_awaited_not_started_again(tmp_path):
    shell = _running_then([_execution()], [_execution(finished=True, ok=True)])
    waited: list[float] = []
    cloud = _cloud(tmp_path, shell, tfvars=TFVARS)
    cloud.sleep = waited.append
    cloud.first_sync()
    assert not shell.ran("jobs execute") and len(waited) == 2


def test_an_awaited_load_that_fails_says_where_to_look(tmp_path):
    shell = _running_then([_execution(finished=True)])
    with pytest.raises(core.Abort) as e:
        _cloud(tmp_path, shell, tfvars=TFVARS).first_sync()
    assert "gcloud logging read" in str(e.value) and not shell.ran("jobs execute")


def test_after_only_failed_loads_a_new_one_starts(tmp_path):
    shell = FakeShell().on("jobs executions list", out=[_execution(finished=True)]).on("jobs execute", "--wait")
    _cloud(tmp_path, shell, tfvars=TFVARS).first_sync()
    assert len(shell.ran("jobs execute")) == 1


def test_waiting_has_an_end(tmp_path):
    shell = FakeShell().on("jobs executions list", out=[_execution()])
    with pytest.raises(core.Abort) as e:
        _cloud(tmp_path, shell, tfvars=TFVARS).first_sync()
    assert "gcloud run jobs executions list" in str(e.value) and not shell.ran("jobs execute")


def test_a_failed_first_sync_says_where_to_look(tmp_path):
    shell = (FakeShell().on("jobs executions list", out=[])
             .on("jobs execute", "--wait", code=1, err="execution failed"))
    with pytest.raises(core.Abort) as e:
        _cloud(tmp_path, shell, tfvars=TFVARS).first_sync()
    assert "gcloud logging read" in str(e.value)


def test_resource_names_are_unchanged():
    """Existing installs: the module speaks about the same resources as the Terraform."""
    tf = "".join(p.read_text() for p in (REPO / "terraform").rglob("*.tf"))
    for name in (gcp.BOT_SERVICE, gcp.COLLECTOR_JOB, gcp.REPOSITORY, gcp.SCHEDULER_JOB):
        assert f'"{name}"' in tf
