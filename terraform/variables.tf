variable "gcp_project_id" {
  type = string
}

variable "gcp_region" {
  type    = string
  default = "europe-west3"
}

variable "data_sources" {
  description = "Where data comes from. Order = priority when merging duplicates (first wins)."
  type        = list(string)
  default     = ["garmin"]

  validation {
    condition     = length(var.data_sources) > 0 && alltrue([for s in var.data_sources : contains(["garmin"], s)])
    error_message = "data_sources: a non-empty list of \"garmin\"."
  }
}

variable "owner_user_id" {
  description = "Internal id of the owner (solo mode): every data row and the bot state are keyed by it. Generated once by `scripts/setup.py config`; never change it on a running install."
  type        = string

  validation {
    condition     = can(regex("^[A-Za-z0-9_-]{8,64}$", var.owner_user_id))
    error_message = "owner_user_id: 8–64 characters, letters, digits, - or _ (setup.py generates a UUID)."
  }
}

variable "tenancy" {
  description = "solo = one owner (the only mode today)."
  type        = string
  default     = "solo"

  validation {
    condition     = contains(["solo"], var.tenancy)
    error_message = "tenancy: only \"solo\" is supported for now."
  }
}

variable "retired_secrets" {
  description = "Secrets no longer in use: kept in Secret Manager with label status=retired, never deleted."
  type        = list(string)
  default     = []
}

variable "sync_schedule" {
  description = "Collector schedule (cron, UTC)."
  type        = string
  default     = "15 */4 * * *"
}

# Secret values (Telegram, AI model, data-source keys) are not Terraform
# variables: they live only in Secret Manager. See docs/setup.md / scripts/setup.py.

variable "llm_vendors" {
  description = "AI model vendors of this installation: claude, openai, gemini (no key: Vertex AI). The first one answers."
  type        = list(string)
  default     = ["claude"]

  validation {
    condition = (length(var.llm_vendors) > 0 && length(distinct(var.llm_vendors)) == length(var.llm_vendors)
    && alltrue([for v in var.llm_vendors : contains(["claude", "openai", "gemini"], v)]))
    error_message = "llm_vendors: a non-empty list of different values from \"claude\", \"openai\", \"gemini\"."
  }
}

variable "bot_models" {
  description = "Optional model per bot task (chat, analysis, weekly, alerts, morning), a model of one of llm_vendors. Empty = built-in defaults."
  type        = map(string)
  default     = {}
}

variable "bot_language" {
  description = "Bot language for menus and commands (ru, en). Empty = each user's Telegram language. Free-form answers always follow the question's language."
  type        = string
  default     = ""
}
