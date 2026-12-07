"""The bot runs under its own service account with only what it uses.

The bot is public (Telegram webhook), so if it is ever compromised it must not reach the
data-source keys, write the warehouse or touch the raw files. It reads the `secondwind`
dataset, keeps state in Firestore and needs the core secrets only.
"""

import re
from pathlib import Path

TF = Path(__file__).resolve().parent.parent / "terraform"
MAIN = (TF / "main.tf").read_text()
CLOUD_RUN = (TF / "modules" / "cloud_run" / "main.tf").read_text()


def _resources(text: str, kind: str) -> dict[str, str]:
    """Bodies of `resource "<kind>" "<name>" { ... }` blocks by name (top-level braces)."""
    out = {}
    for m in re.finditer(rf'^resource "{kind}" "([\w-]+)" {{\n(.*?)^}}', text, re.M | re.S):
        out[m.group(1)] = m.group(2)
    return out


def _bot_member(body: str) -> bool:
    return "google_service_account.bot.email" in body


def test_bot_has_its_own_service_account():
    assert "bot" in _resources(MAIN, "google_service_account")
    bot_service = _resources(CLOUD_RUN, "google_cloud_run_v2_service")["bot"]
    assert "var.bot_service_account" in bot_service
    assert "var.service_account" not in bot_service.replace("var.bot_service_account", "")


def test_bot_project_roles_are_only_query_jobs_and_firestore():
    """Plus, only with Gemini, a role of its own that may call models (test_gemini_vendor.py)."""
    roles = {re.search(r'role\s*=\s*"?([^"\n]+)"?', b).group(1).strip()
             for b in _resources(MAIN, "google_project_iam_member").values() if _bot_member(b)}
    assert roles == {"roles/bigquery.jobUser", "roles/datastore.user",
                     "google_project_iam_custom_role.gemini_caller[0].name"}


def test_bot_reads_only_the_secondwind_dataset():
    grants = [b for b in _resources(MAIN, "google_bigquery_dataset_iam_member").values() if _bot_member(b)]
    assert len(grants) == 1
    assert 'role       = "roles/bigquery.dataViewer"' in grants[0] or "roles/bigquery.dataViewer" in grants[0]
    assert "module.secondwind.dataset_id" in grants[0]


def test_bot_reads_only_the_core_secrets():
    grants = [b for b in _resources(MAIN, "google_secret_manager_secret_iam_member").values() if _bot_member(b)]
    assert len(grants) == 1
    assert "local.core_secrets" in grants[0]
    assert "roles/secretmanager.secretAccessor" in grants[0]


def test_bot_gets_nothing_on_the_raw_bucket():
    for b in _resources(MAIN, "google_storage_bucket_iam_member").values():
        assert not _bot_member(b)


# ---- fitness-runner: the collector job and the scheduler that starts it ----

def _runner_member(body: str) -> bool:
    return "google_service_account.runner.email" in body


def test_runner_project_roles_are_only_query_jobs():
    """No project-wide data, secret, Firestore or Cloud Run rights: they are granted per resource."""
    roles = {re.search(r'role\s*=\s*"([^"]+)"', b).group(1)
             for b in _resources(MAIN, "google_project_iam_member").values() if _runner_member(b)}
    assert roles == {"roles/bigquery.jobUser"}


def test_runner_writes_only_the_secondwind_dataset():
    grants = [b for b in _resources(MAIN, "google_bigquery_dataset_iam_member").values() if _runner_member(b)]
    assert len(grants) == 1
    assert "roles/bigquery.dataEditor" in grants[0]
    assert "module.secondwind.dataset_id" in grants[0]


def test_runner_reads_only_the_data_source_secrets():
    grants = [b for b in _resources(MAIN, "google_secret_manager_secret_iam_member").values() if _runner_member(b)]
    assert len(grants) == 1
    assert "local.collector_secrets" in grants[0]
    assert "roles/secretmanager.secretAccessor" in grants[0]


def test_runner_may_start_only_the_collector_job():
    grants = [b for b in _resources(MAIN, "google_cloud_run_v2_job_iam_member").values() if _runner_member(b)]
    assert len(grants) == 1
    assert "roles/run.invoker" in grants[0]
    assert "module.cloud_run.collector_job_name" in grants[0]


def test_runner_keeps_the_raw_bucket():
    grants = [b for b in _resources(MAIN, "google_storage_bucket_iam_member").values() if _runner_member(b)]
    assert len(grants) == 1 and "google_storage_bucket.raw.name" in grants[0]
