"""Google Cloud: project and billing, settings, Terraform, secrets, images, Cloud Run.

Nothing is remembered between runs: each action looks at what already exists. An existing install
keeps its settings file, its owner id and its resource names; removing anything and replacing a
running install's program are asked separately and default to "no".
"""

from __future__ import annotations

import hashlib
import io
import json
import os
import platform
import re
import time
import urllib.request
import uuid
import zipfile
from collections.abc import Callable
from pathlib import Path

from .. import core, images
from ..models import MODELS, gemini

BOT_SERVICE = "fitness-bot"
COLLECTOR_JOB = "fitness-collector"
SCHEDULER_JOB = "fitness-daily-sync"
REPOSITORY = "fitness-ai"
APPS = ("collector", "bot")                  # the bot last: it marks a finished update
IMAGE_SOURCE = "ghcr.io/vlanty/second-wind"  # a fork sets SECONDWIND_IMAGES to its own
DEFAULT_REGION = "europe-west3"
DEFAULT_SCHEDULE = "15 */4 * * *"
BASE_TARGETS = ("google_project_service.apis", "google_artifact_registry_repository.repo", "module.secrets")
PREREQUISITE_APIS = ("serviceusage.googleapis.com", "cloudresourcemanager.googleapis.com",
                     "cloudbilling.googleapis.com")

# Used only when no suitable Terraform is installed. Checksums: releases.hashicorp.com, SHA256SUMS.
TERRAFORM_VERSION = "1.17.2"
TERRAFORM_MINIMUM = (1, 7)
TERRAFORM_SHA256 = {
    "linux_amd64": "e6f16b2f0b137ee5729caa8c4e79a3bae4ee261acd198a1fcfa8584a6296605b",
    "linux_arm64": "858e08c181a76b6b223e8c767a8e983922eebe2d062db949a2de66ce040c368c",
    "darwin_amd64": "66b472dcc36cf770d83757ed4d002c476174842c05c68637b40a7e99519cf3e1",
    "darwin_arm64": "da0c7ef278a911347862758e7573a5907365e66485c2637cf5c217c5e227992e",
}
PLAN_FILE = "wizard.tfout"
ATTEMPTS, WAIT_SECONDS = 5, 30
SYNC_CHECKS, SYNC_CHECK_SECONDS = 250, 30     # a little over the job's own two-hour limit
# A Google API switched on a moment ago may answer like this for a minute or two.
NOT_YET = ("SERVICE_DISABLED", "has not been used", "it is disabled", "accessNotConfigured")


def terraform_platform() -> str:
    machine = {"x86_64": "amd64", "amd64": "amd64", "arm64": "arm64", "aarch64": "arm64"}
    return f"{platform.system().lower()}_{machine.get(platform.machine().lower(), platform.machine().lower())}"


def _download(url: str) -> bytes:
    try:
        with urllib.request.urlopen(url, timeout=120) as response:  # noqa: S310 - fixed https host
            return response.read()
    except (OSError, ValueError) as e:
        raise core.Abort(f"download failed: {url} ({type(e).__name__})") from None


class _Secrets:
    """Secret Manager. Values travel through stdin only."""

    def __init__(self, cloud: "GCP") -> None:
        self.cloud = cloud

    def has(self, name: str) -> bool:
        return bool(self.cloud._gcloud("secrets", "versions", "list", name, "--filter=state:enabled",
                                       "--limit=1", "--format=value(name)").out)

    def put(self, name: str, value: str) -> None:
        self.cloud._gcloud("secrets", "versions", "add", name, "--data-file=-", input=value)

    def read(self, name: str) -> str:
        return self.cloud._gcloud("secrets", "versions", "access", "latest", f"--secret={name}").out.strip()


class GCP:
    TITLE = "Google Cloud"
    KEYLESS_MODELS = ("gemini",)          # Vertex AI under the bot's service account: no key to type

    def __init__(self, shell=core.shell, ui: core.UI | None = None, root: Path | None = None,
                 home: Path | None = None, sleep: Callable[[float], None] = time.sleep,
                 fetch: Callable[[str], bytes] = _download, transfer=images, http=core.http) -> None:
        self.shell, self.ui, self.sleep, self.fetch, self.http = shell, ui or core.UI(), sleep, fetch, http
        self.transfer = transfer
        self.root = Path(root or Path(__file__).resolve().parents[3])
        self.home = Path(home or Path.home())
        self.tf_dir = self.root / "terraform"
        self.tfvars = self.tf_dir / "terraform.tfvars"
        self.terraform = "terraform"
        self.secrets = _Secrets(self)
        self._initialised = False
        self._keep_running_images = False

    # ---------- commands ----------

    def _run(self, argv: list[str], input: str | None = None, stream: bool = False) -> core.Result:   # noqa: A002
        for attempt in range(1, ATTEMPTS + 1):
            result = self.shell(argv, input=input, stream=stream)
            if result.code == 0:
                return result
            if attempt == ATTEMPTS or not any(mark in result.err for mark in NOT_YET):
                break
            self._wait()
        raise core.Abort(f"command failed: {' '.join(argv[:5])} …\n{result.err}")

    def _wait(self) -> None:
        self.ui.say(f"Google is still switching a service on; trying again in {WAIT_SECONDS} s.")
        self.sleep(WAIT_SECONDS)

    def _gcloud(self, *args: str, project: str | None = None, **kw) -> core.Result:
        return self._run(["gcloud", *args, f"--project={project or self.project}"], **kw)

    def _json(self, result: core.Result):
        try:
            return json.loads(result.out or "null")
        except ValueError:
            raise core.Abort("a command did not answer with JSON") from None

    # ---------- preflight ----------

    def preflight(self) -> None:
        os.environ["CLOUDSDK_CORE_DISABLE_PROMPTS"] = "1"      # gcloud must not stop to ask by itself
        who = self.shell(["gcloud", "auth", "list", "--filter=status:ACTIVE", "--format=value(account)"])
        if who.code == 127:
            raise core.Abort("gcloud is not installed. The simplest way is to run this in Google Cloud Shell "
                             "(shell.cloud.google.com).")
        if who.code != 0 or not who.out:
            raise core.Abort("You are not signed in to Google Cloud. Run: gcloud auth login "
                             "(on your own computer also: gcloud auth application-default login)")
        self.ui.say(f"✔ signed in as {who.out.splitlines()[0]}")
        self.ensure_terraform()

    def _terraform_suits(self, binary: str) -> bool:
        result = self.shell([binary, "version", "-json"])
        if result.code != 0:
            return False
        try:
            found = tuple(int(x) for x in json.loads(result.out)["terraform_version"].split(".")[:2])
        except (ValueError, KeyError, TypeError):
            return False
        return found >= TERRAFORM_MINIMUM

    def ensure_terraform(self) -> None:
        own = self.home / ".second-wind" / "bin" / "terraform"
        if self._terraform_suits("terraform"):
            return
        if own.exists() and self._terraform_suits(str(own)):
            self.terraform = str(own)
            return
        target = terraform_platform()
        if target not in TERRAFORM_SHA256:
            raise core.Abort(f"Install Terraform {TERRAFORM_MINIMUM[0]}.{TERRAFORM_MINIMUM[1]} or newer "
                             f"(no ready download for {target}).")
        if not self.ui.confirm(f"Terraform is needed. Download version {TERRAFORM_VERSION} from HashiCorp "
                               f"into {own.parent}?", default=True):
            raise core.Abort("Terraform is needed to create the resources")
        name = f"terraform_{TERRAFORM_VERSION}_{target}.zip"
        data = self.fetch(f"https://releases.hashicorp.com/terraform/{TERRAFORM_VERSION}/{name}")
        if hashlib.sha256(data).hexdigest() != TERRAFORM_SHA256[target]:
            raise core.Abort(f"the downloaded {name} has a wrong checksum; nothing was installed")
        own.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            own.write_bytes(archive.read("terraform"))
        own.chmod(0o755)
        self.terraform = str(own)
        self.ui.say("✔ Terraform installed, checksum verified")

    # ---------- project and billing ----------

    def choose_project(self) -> str:
        current = self.shell(["gcloud", "config", "get-value", "project"]).out.replace("(unset)", "").strip()
        listed = self._json(self._run(["gcloud", "projects", "list", "--format=json"])) or []
        ids = [p["projectId"] for p in listed]
        if ids:
            new = "+new"
            picked = self.ui.choose("Google Cloud project:",
                                    [*((i, i) for i in ids), (new, "create a new project")],
                                    default=current if current in ids else None)
            if picked != new:
                return picked
        while True:
            project = self.ui.ask("ID for the new project (for example second-wind-anna)")
            if not re.fullmatch(r"[a-z][a-z0-9-]{4,28}[a-z0-9]", project):
                self.ui.say("6–30 characters: small Latin letters, digits and hyphens, starting with a letter.")
                continue
            if project in ids:
                return project
            if not self.ui.confirm(f"Create the project {project} in your Google account?"):
                raise core.Abort("no project chosen")
            created = self.shell(["gcloud", "projects", "create", project])
            if created.code == 0:
                return project
            self.ui.say(f"✘ Google refused: {created.err}\nProject IDs are unique across all of Google Cloud; "
                        "try another one.")

    def ensure_billing(self, project: str) -> None:
        self._gcloud("services", "enable", *PREREQUISITE_APIS, project=project)
        # --project: the request counts against the chosen project, where the billing API is now on.
        info = self._json(self._gcloud("billing", "projects", "describe", project, "--format=json",
                                       project=project))
        if info and info.get("billingEnabled"):
            return
        accounts = self._json(self._gcloud("billing", "accounts", "list", "--filter=open=true", "--format=json",
                                           project=project)) or []
        if not accounts:
            raise core.Abort("Your Google account has no billing account yet. Create one (it needs a card): "
                             "https://console.cloud.google.com/billing")
        names = {a["name"].split("/")[-1]: a.get("displayName", "") for a in accounts}
        account = next(iter(names))
        if len(names) > 1:
            account = self.ui.choose("Billing account:", [(k, f"{v} ({k})") for k, v in names.items()])
        if not self.ui.confirm(f"Link billing account “{names[account]}” to project {project}?"):
            raise core.Abort("the project needs billing: Google Cloud does not run services without it")
        self._gcloud("billing", "projects", "link", project, f"--billing-account={account}", project=project)

    # ---------- settings (terraform.tfvars) ----------

    def _setting(self, name: str) -> str:
        if not self.tfvars.exists():
            raise core.Abort("no terraform/terraform.tfvars yet; run first: python3 scripts/setup.py")
        found = re.search(rf'^\s*{name}\s*=\s*"([^"]*)"', self.tfvars.read_text(encoding="utf-8"), re.M)
        if not found or not found.group(1):
            raise core.Abort(f"{name} is not set in terraform/terraform.tfvars")
        return found.group(1)

    @property
    def project(self) -> str:
        return self._setting("gcp_project_id")

    @property
    def region(self) -> str:
        return self._setting("gcp_region")

    def settings_done(self) -> bool:
        return self.tfvars.exists()

    def _find_bot(self, project: str) -> dict | None:
        """The bot already running in the project, if any."""
        result = self.shell(["gcloud", "run", "services", "list", f"--project={project}", "--format=json"])
        if result.code != 0:
            if any(mark in result.err for mark in (*NOT_YET, "not enabled")):
                return None
            raise core.Abort(f"cannot tell whether the bot is already installed:\n{result.err}")
        return next((s for s in self._json(result) or []
                     if s.get("metadata", {}).get("name") == BOT_SERVICE), None)

    def llm_vendors(self) -> list[str]:
        """The AI models of this installation (the first one answers); Claude when nothing says otherwise."""
        text = self.tfvars.read_text(encoding="utf-8") if self.tfvars.exists() else ""
        if not re.search(r"^\s*llm_vendors\s*=", text, re.M):
            return ["claude"]
        found = re.search(r"^\s*llm_vendors\s*=\s*\[([^\]]*)\]", text, re.M)
        return self._known_vendors(re.findall(r'"([^"]*)"', found.group(1)) if found else [])

    def _known_vendors(self, vendors: list[str]) -> list[str]:
        if not vendors or len(set(vendors)) != len(vendors) or not set(vendors) <= set(MODELS):
            raise core.Abort(f"llm_vendors must list different values from {', '.join(MODELS)}; "
                             "fix it in terraform/terraform.tfvars (or in the bot's LLM_VENDORS)")
        return vendors

    def settings(self, choose_models: Callable[[], list[str]] | None = None) -> None:
        """Writes the settings file once. An existing file is never rewritten."""
        if self.tfvars.exists():
            self.ui.say("terraform/terraform.tfvars exists: left as it is")
            return
        project = self.choose_project()
        self.ensure_billing(project)
        bot = self._find_bot(project)
        extra: list[str] = []
        vendors = ["claude"]
        if bot:
            self.ui.say("The bot is already installed in this project: restoring its settings.")
            containers = bot.get("spec", {}).get("template", {}).get("spec", {}).get("containers") or [{}]
            env = {e["name"]: e.get("value", "") for e in containers[0].get("env") or []}
            owner = env.get("OWNER_USER_ID", "")
            region = bot["metadata"].get("labels", {}).get("cloud.googleapis.com/location", "")
            if not owner or not region:
                raise core.Abort("the running bot does not tell its owner id or region. All data is stored under "
                                 "that id, so a new one is not made up: restore terraform/terraform.tfvars by hand.")
            schedule = self._json(self._run([
                "gcloud", "scheduler", "jobs", "describe", SCHEDULER_JOB, f"--location={region}",
                f"--project={project}", "--format=json"]))["schedule"]
            sources = [s for s in env.get("DATA_SOURCES", "garmin").split(",") if s]
            if env.get("LLM_VENDORS"):
                vendors = self._known_vendors([v.strip() for v in env["LLM_VENDORS"].split(",") if v.strip()])
            if env.get("BOT_LANGUAGE"):
                extra.append(f'bot_language   = "{env["BOT_LANGUAGE"]}"')
            models = {k.removeprefix("MODEL_").lower(): v for k, v in env.items() if k.startswith("MODEL_")}
            if models:
                extra.append("bot_models     = { " + ", ".join(f'{k} = "{v}"' for k, v in models.items()) + " }")
        else:
            region = self.ui.ask("Region", DEFAULT_REGION)
            schedule = self.ui.ask("How often to fetch data (cron, UTC)", DEFAULT_SCHEDULE)
            owner, sources = str(uuid.uuid4()), ["garmin"]
            if choose_models:
                vendors = choose_models()
        if vendors != ["claude"]:                  # the default needs no line
            extra.insert(0, f"llm_vendors    = {json.dumps(vendors)} # the first one answers")
        lines = [f'gcp_project_id = "{project}"',
                 f'gcp_region     = "{region}"',
                 f"data_sources   = {json.dumps(sources)}",
                 f'sync_schedule  = "{schedule}"',
                 f'owner_user_id  = "{owner}" # never change: all data is stored under it',
                 *extra,
                 "# retired_secrets = [] # secrets no longer needed: kept and labelled status=retired"]
        self.tfvars.write_text("\n".join(lines) + "\n", encoding="utf-8")
        self.ui.say("✔ wrote terraform/terraform.tfvars (it stays on this machine)")

    # ---------- Terraform ----------

    def _tf(self, *args: str) -> list[str]:
        return [self.terraform, f"-chdir={self.tf_dir}", *args]

    def _ensure_state_bucket(self) -> None:
        bucket = f"gs://{self.project}-tfstate"
        found = self.shell(["gcloud", "storage", "buckets", "describe", bucket, f"--project={self.project}"])
        if found.code == 0:
            return
        if "not found" not in found.err.lower() and "404" not in found.err:
            raise core.Abort(f"cannot check the bucket {bucket}:\n{found.err}")
        if not self.ui.confirm(f"Create the private bucket {bucket} for the deployment state?", default=True):
            raise core.Abort("the deployment state needs a bucket")
        self._gcloud("storage", "buckets", "create", bucket, f"--location={self.region}",
                     "--uniform-bucket-level-access", "--public-access-prevention")
        self._gcloud("storage", "buckets", "update", bucket, "--versioning")

    def _init(self) -> None:
        if not self._initialised:
            self._run(self._tf("init", "-input=false", "-reconfigure",
                               f"-backend-config=bucket={self.project}-tfstate"))
            self._initialised = True

    def apply(self, targets: tuple[str, ...] = ()) -> None:
        """Shows what would change, asks, and applies exactly what was shown."""
        self._init()
        flags = [f"-target={t}" for t in targets]
        for attempt in range(1, ATTEMPTS + 1):
            plan = self.shell(self._tf("plan", "-input=false", "-detailed-exitcode", f"-out={PLAN_FILE}", *flags))
            if plan.code == 0:
                self.ui.say("Nothing to change.")
                return
            if plan.code == 2:
                self._confirm_plan()
                done = self.shell(self._tf("apply", "-input=false", PLAN_FILE), stream=True)
                (self.tf_dir / PLAN_FILE).unlink(missing_ok=True)
                if done.code == 0:
                    return
                error = done.err
            else:
                error = plan.err
            if attempt == ATTEMPTS or not any(mark in error for mark in NOT_YET):
                raise core.Abort(f"Terraform failed:\n{error}")
            self._wait()

    def _confirm_plan(self) -> None:
        shown = self._json(self._run(self._tf("show", "-json", PLAN_FILE)))
        removed = False
        self.ui.say("Planned changes:")
        for change in shown.get("resource_changes") or []:
            actions = change["change"]["actions"]
            if actions in (["no-op"], ["read"]):
                continue
            removed = removed or "delete" in actions
            self.ui.say(f"  {'+'.join(actions):<14} {change['address']}")
        question = ("Some resources would be REMOVED or REPLACED, which can lose data. Apply anyway?" if removed
                    else "Apply these changes?")
        if not self.ui.confirm(question, default=not removed):
            (self.tf_dir / PLAN_FILE).unlink(missing_ok=True)
            raise core.Abort("nothing was changed")

    def prepare_base(self) -> None:
        self._ensure_state_bucket()
        self._gcloud("services", "enable", *PREREQUISITE_APIS)
        self.apply(BASE_TARGETS)
        if "gemini" in self.llm_vendors():
            self.check_gemini()

    def check_gemini(self) -> None:
        """One tiny request to Vertex AI (a fraction of a cent): the project may call Gemini where the bot will.
        The bot's own permission is granted later, by Terraform."""
        location = gemini.vertex_location(self.region)
        # A short-lived token of the signed-in account: kept in memory, sent only to Google.
        token = self._run(["gcloud", "auth", "print-access-token"]).out.strip()
        headers = {"Authorization": f"Bearer {token}", "content-type": "application/json"}
        for attempt in range(1, ATTEMPTS + 1):
            try:
                status, raw = self.http("POST", gemini.vertex_url(self.project, location), headers,
                                        gemini.tiny_request())
            except core.NetworkError as e:
                raise core.Abort(f"cannot reach Vertex AI to check Gemini ({e})") from None
            if status == 200:
                self.ui.say(f"✔ Gemini answers in Vertex AI (location {location})")
                return
            kind, message, reasons = gemini.error_of(raw)
            starting = "SERVICE_DISABLED" in reasons or any(mark in message for mark in NOT_YET)
            if not starting or attempt == ATTEMPTS:
                break
            self._wait()
        raise core.Abort(
            f"Gemini cannot be called in project {self.project}, location {location} "
            f"(HTTP {status}{' ' + kind if kind else ''}). Check that billing is on and that you may use "
            "Vertex AI in this project, then run the installer again.")

    # ---------- images ----------

    @property
    def registry(self) -> str:
        return f"{self.region}-docker.pkg.dev/{self.project}/{REPOSITORY}"

    def _commit(self) -> str:
        return self._run(["git", "-C", str(self.root), "rev-parse", "HEAD"]).out

    def _digest(self, ref: str) -> str | None:
        result = self.shell(["gcloud", "artifacts", "docker", "images", "describe", ref, "--format=json",
                             f"--project={self.project}"])
        if result.code != 0:
            return None
        return (self._json(result) or {}).get("image_summary", {}).get("digest")

    def _running_digest(self) -> str | None:
        """The image the bot runs now; None if the bot is not installed yet."""
        where = [f"--region={self.region}", f"--project={self.project}", "--format=json"]
        service = self.shell(["gcloud", "run", "services", "describe", BOT_SERVICE, *where])
        if service.code != 0:
            if re.search(r"cannot find|not found|could not be found", service.err, re.I):
                return None
            raise core.Abort(f"cannot look at the bot service:\n{service.err}")
        revision = (self._json(service) or {}).get("status", {}).get("latestReadyRevisionName")
        if not revision:
            return ""
        shown = self._json(self._run(["gcloud", "run", "revisions", "describe", revision, *where]))
        return shown.get("status", {}).get("imageDigest", "").split("@")[-1]

    def images_done(self) -> bool:
        commit = self._commit()
        for app in APPS:
            ours = self._digest(f"{self.registry}/{app}:{commit}")
            if not ours or ours != self._digest(f"{self.registry}/{app}:latest"):
                return False
        return True

    def deliver_images(self) -> None:
        """Copies the published images of exactly this version of the code; nothing is built here."""
        commit = self._commit()
        if self._running_digest() is not None and not self.ui.confirm(
                f"The bot is already running. Replace its program with version {commit[:7]}?"):
            self._keep_running_images = True
            self.ui.say("The running program is kept.")
            return
        source = os.environ.get("SECONDWIND_IMAGES", "").rstrip("/") or IMAGE_SOURCE
        try:                    # find both before changing anything
            found = [(app, self.transfer.find(f"{source}/{app}", commit)) for app in APPS]
        except core.Abort as e:
            raise core.Abort(
                f"cannot get the images {source} of version {commit[:7]}.\n{e}\n"
                "Images appear a few minutes after a change reaches the main branch; a copy of the code "
                "with local commits has none. A fork's packages must be public.") from None
        # A short-lived token of the signed-in account: kept in memory, sent only to its own registry.
        token = self._run(["gcloud", "auth", "print-access-token"]).out.strip()
        for app, image in found:
            self.transfer.copy(image, f"{self.registry}/{app}", (commit, "latest"),
                               ("oauth2accesstoken", token), self.ui.say)

    # ---------- deployment ----------

    def deploy(self) -> None:
        self.apply()
        if self._keep_running_images:
            return
        running = self._running_digest()
        latest = self._digest(f"{self.registry}/bot:latest")
        if running is None or not latest or running == latest:
            return
        # Cloud Run pins an image when it is updated: a new `latest` alone does not reach it.
        self.ui.say("Moving Cloud Run to the new images.")
        for kind, name, app in (("jobs", COLLECTOR_JOB, "collector"), ("services", BOT_SERVICE, "bot")):
            self._gcloud("run", kind, "update", name, f"--region={self.region}",
                         f"--image={self.registry}/{app}:latest")

    def bot_url(self) -> str:
        self._init()
        return self._run(self._tf("output", "-raw", "bot_url")).out

    # ---------- first data load ----------

    def _executions(self) -> list[dict]:
        return self._json(self._gcloud("run", "jobs", "executions", "list", f"--job={COLLECTOR_JOB}",
                                       f"--region={self.region}", "--format=json")) or []

    def first_sync_done(self) -> bool:
        return any(r.get("status", {}).get("succeededCount") for r in self._executions())

    def _sync_failed(self, detail: str = "") -> core.Abort:
        return core.Abort(
            f"the first data load failed.\n{detail}\nWhat happened:\n"
            f"  gcloud logging read 'resource.labels.job_name=\"{COLLECTOR_JOB}\" AND severity>=WARNING' "
            f"--project={self.project} --freshness=1d --limit=20")

    def _await_sync(self, name: str) -> None:
        """Waits for a load started earlier: it goes on in the cloud even if the terminal was closed."""
        self.ui.say("A data load is already running: waiting for it (you can leave this window open).")
        for _ in range(SYNC_CHECKS):
            self.sleep(SYNC_CHECK_SECONDS)
            status: dict = next((r.get("status", {}) for r in self._executions()
                                 if r.get("metadata", {}).get("name") == name), {})
            if status.get("completionTime"):
                if status.get("succeededCount"):
                    return
                raise self._sync_failed()
            self.ui.say("  still loading…")
        raise core.Abort("the data load is still not finished. Look at it later:\n"
                         f"  gcloud run jobs executions list --job={COLLECTOR_JOB} --region={self.region} "
                         f"--project={self.project}")

    def first_sync(self) -> None:
        running = next((r for r in self._executions() if not r.get("status", {}).get("completionTime")), None)
        if running:
            self._await_sync(running["metadata"]["name"])
            return
        self.ui.say("Fetching your data (a few minutes)…")
        result = self.shell(["gcloud", "run", "jobs", "execute", COLLECTOR_JOB, f"--region={self.region}",
                             f"--project={self.project}", "--wait"], stream=True)
        if result.code != 0:
            raise self._sync_failed(result.err)
