terraform {
  required_version = ">= 1.7"

  # State lives in a GCS bucket (created by scripts/setup.py):
  #   terraform init -backend-config="bucket=<project>-tfstate"
  backend "gcs" {
    prefix = "fitness-ai"
  }

  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "~> 5.0"
    }
  }
}

provider "google" {
  project = var.gcp_project_id
  region  = var.gcp_region
}

locals {
  # The API key of each AI vendor. Gemini has none here: the bot reaches it through Vertex AI under
  # its own service account.
  llm_secrets = {
    claude = "anthropic_api_key"
    openai = "openai_api_key"
  }

  # Secrets every deployment needs: Telegram and the keys of the chosen AI vendors.
  core_secrets = concat(["telegram_bot_token", "telegram_chat_id", "telegram_webhook_secret"],
  [for v in var.llm_vendors : local.llm_secrets[v] if contains(keys(local.llm_secrets), v)])

  # Where Vertex AI runs Gemini: the EU or US multi-region for a region there (data stays in it),
  # otherwise the global endpoint (no promise where).
  gemini_location = (startswith(var.gcp_region, "europe-") ? "eu" : startswith(var.gcp_region, "us-") ? "us"
  : "global")

  # Secrets per data source. Add a new source here (and in secondwind/apps/collector/sources).
  source_secrets = {
    garmin = ["garmin_personal_api_key"]
  }

  collector_secrets = distinct(flatten([for s in var.data_sources : local.source_secrets[s]]))
}

# GCP APIs the project needs
resource "google_project_service" "apis" {
  for_each = toset(concat([
    "run.googleapis.com",
    "cloudscheduler.googleapis.com",
    "secretmanager.googleapis.com",
    "bigquery.googleapis.com",
    "artifactregistry.googleapis.com",
    "storage.googleapis.com",
    "firestore.googleapis.com",
  ], contains(var.llm_vendors, "gemini") ? ["aiplatform.googleapis.com"] : []))
  service            = each.value
  disable_on_destroy = false
}

# Service account of the collector job and of the scheduler that starts it.
resource "google_service_account" "runner" {
  account_id   = "fitness-runner"
  display_name = "Fitness AI Runner"
  depends_on   = [google_project_service.apis]
}

resource "google_project_iam_member" "runner_bq_job" {
  project = var.gcp_project_id
  role    = "roles/bigquery.jobUser"
  member  = "serviceAccount:${google_service_account.runner.email}"
}

# The collector writes only the `secondwind` dataset (the legacy `fitness` dataset is frozen),
# reads only the data-source keys, and the scheduler may start only the collector job.
resource "google_bigquery_dataset_iam_member" "runner_write_secondwind" {
  dataset_id = module.secondwind.dataset_id
  role       = "roles/bigquery.dataEditor"
  member     = "serviceAccount:${google_service_account.runner.email}"
}

resource "google_secret_manager_secret_iam_member" "runner_secrets" {
  for_each  = toset(local.collector_secrets)
  secret_id = module.secrets.secret_ids[each.key]
  role      = "roles/secretmanager.secretAccessor"
  member    = "serviceAccount:${google_service_account.runner.email}"
}

resource "google_cloud_run_v2_job_iam_member" "runner_start_collector" {
  location = var.gcp_region
  name     = module.cloud_run.collector_job_name
  role     = "roles/run.invoker"
  member   = "serviceAccount:${google_service_account.runner.email}"
}

# Bot state (profile, goals, settings, usage). Only the "(default)" database is in the free tier.
resource "google_firestore_database" "state" {
  name                    = "(default)"
  location_id             = var.gcp_region
  type                    = "FIRESTORE_NATIVE"
  delete_protection_state = "DELETE_PROTECTION_ENABLED"
  deletion_policy         = "ABANDON"
  depends_on              = [google_project_service.apis]
}

# The bot gets its own account: it is public (Telegram webhook), so it holds only what it uses.
# It reads the `secondwind` dataset, keeps state in Firestore and needs the core secrets; no
# data-source keys, no warehouse writes, no raw files. The collector and scheduler stay on runner.
resource "google_service_account" "bot" {
  account_id   = "fitness-bot"
  display_name = "Second Wind bot"
  depends_on   = [google_project_service.apis]
}

resource "google_project_iam_member" "bot_bq_job" {
  project = var.gcp_project_id
  role    = "roles/bigquery.jobUser"
  member  = "serviceAccount:${google_service_account.bot.email}"
}

resource "google_project_iam_member" "bot_firestore" {
  project = var.gcp_project_id
  role    = "roles/datastore.user"
  member  = "serviceAccount:${google_service_account.bot.email}"
}

resource "google_bigquery_dataset_iam_member" "bot_read_secondwind" {
  dataset_id = module.secondwind.dataset_id
  role       = "roles/bigquery.dataViewer"
  member     = "serviceAccount:${google_service_account.bot.email}"
}

# With Gemini the bot may call Google's models in Vertex AI, and nothing else there.
resource "google_project_iam_custom_role" "gemini_caller" {
  count       = contains(var.llm_vendors, "gemini") ? 1 : 0
  role_id     = "secondwindGeminiCaller"
  title       = "Second Wind: call Gemini models"
  permissions = ["aiplatform.endpoints.predict"]
  depends_on  = [google_project_service.apis]
}

resource "google_project_iam_member" "bot_gemini" {
  count   = contains(var.llm_vendors, "gemini") ? 1 : 0
  project = var.gcp_project_id
  role    = google_project_iam_custom_role.gemini_caller[0].name
  member  = "serviceAccount:${google_service_account.bot.email}"
}

resource "google_secret_manager_secret_iam_member" "bot_secrets" {
  for_each  = toset(local.core_secrets)
  secret_id = module.secrets.secret_ids[each.key]
  role      = "roles/secretmanager.secretAccessor"
  member    = "serviceAccount:${google_service_account.bot.email}"
}

# Artifact Registry for the Docker images
resource "google_artifact_registry_repository" "repo" {
  location      = var.gcp_region
  repository_id = "fitness-ai"
  format        = "DOCKER"
  depends_on    = [google_project_service.apis]
}

# Raw provider files (.FIT archives etc.)
resource "google_storage_bucket" "raw" {
  name                        = "${var.gcp_project_id}-fitness-raw"
  location                    = var.gcp_region
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"
  force_destroy               = false
  depends_on                  = [google_project_service.apis]

  lifecycle {
    prevent_destroy = true
  }
}

resource "google_storage_bucket_iam_member" "runner_raw" {
  bucket = google_storage_bucket.raw.name
  role   = "roles/storage.objectAdmin"
  member = "serviceAccount:${google_service_account.runner.email}"
}

module "secrets" {
  source       = "./modules/secrets"
  secret_names = concat(local.core_secrets, local.collector_secrets)
  retired      = var.retired_secrets
  depends_on   = [google_project_service.apis]
}

module "bigquery" {
  source       = "./modules/bigquery"
  project_id   = var.gcp_project_id
  data_sources = var.data_sources
  depends_on   = [google_project_service.apis]
}

# The universal data model (dataset `secondwind`). The legacy dataset `fitness` above is frozen.
module "secondwind" {
  source       = "./modules/secondwind"
  project_id   = var.gcp_project_id
  data_sources = var.data_sources
  registry_dir = "${path.root}/../secondwind/contracts/registry"
  schemas_dir  = "${path.root}/../secondwind/contracts/schemas"
  depends_on   = [google_project_service.apis]
}

module "cloud_run" {
  source              = "./modules/cloud_run"
  project_id          = var.gcp_project_id
  region              = var.gcp_region
  service_account     = google_service_account.runner.email
  bot_service_account = google_service_account.bot.email
  image_base          = "${var.gcp_region}-docker.pkg.dev/${var.gcp_project_id}/fitness-ai"
  bq_dataset          = module.secondwind.dataset_id
  data_sources        = var.data_sources
  raw_bucket          = google_storage_bucket.raw.name
  bot_secrets         = local.core_secrets
  collector_secrets   = local.collector_secrets
  bot_models          = var.bot_models
  llm_vendors         = var.llm_vendors
  gemini_location     = local.gemini_location
  bot_language        = var.bot_language
  owner_user_id       = var.owner_user_id
  tenancy             = var.tenancy
  # The bot's grants must exist before a revision under the new account starts.
  depends_on = [module.secrets, module.secondwind, google_artifact_registry_repository.repo,
    google_project_iam_member.bot_bq_job, google_project_iam_member.bot_firestore, google_project_iam_member.bot_gemini,
  google_bigquery_dataset_iam_member.bot_read_secondwind, google_secret_manager_secret_iam_member.bot_secrets]
}

module "scheduler" {
  source          = "./modules/scheduler"
  region          = var.gcp_region
  schedule        = var.sync_schedule
  collector_job   = module.cloud_run.collector_job_name
  service_account = google_service_account.runner.email
  project_id      = var.gcp_project_id
  depends_on      = [module.cloud_run]
}
