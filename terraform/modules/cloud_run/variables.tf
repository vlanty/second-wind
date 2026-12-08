variable "project_id" { type = string }
variable "region" { type = string }
variable "service_account" { type = string }
variable "bot_service_account" { type = string }
variable "image_base" { type = string }
variable "bq_dataset" { type = string }
variable "data_sources" { type = list(string) }
variable "raw_bucket" { type = string }
variable "bot_secrets" { type = list(string) }
variable "collector_secrets" { type = list(string) }
variable "bot_models" {
  type    = map(string)
  default = {}
}
variable "llm_vendors" {
  type    = list(string)
  default = ["claude"]
}
variable "owner_user_id" { type = string }
variable "tenancy" { type = string }
variable "bot_language" {
  type    = string
  default = ""
}
variable "gemini_location" {
  description = "Vertex AI location of Gemini (eu, us, global); used only when llm_vendors has gemini."
  type        = string
  default     = "global"
}
