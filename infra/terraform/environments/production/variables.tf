variable "project_id" {
  type = string
}

variable "region" {
  type    = string
  default = "us-central1"
}

variable "billing_account_id" {
  type = string
}

variable "budget_alert_email" {
  type    = string
  default = ""
}

variable "github_repository" {
  type    = string
  default = "ManikumarPokala/ONEBE"
}

variable "web_origin" {
  type = string
}

variable "api_image" {
  type = string
}

variable "web_image" {
  type = string
}

variable "media_image" {
  type = string
}

variable "vllm_image" {
  type    = string
  default = "vllm/vllm-openai:v0.9.1"
}

variable "model_id" {
  type    = string
  default = "google/gemma-4-12B-it-qat-w4a16-ct"
}
