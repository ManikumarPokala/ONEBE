variable "project_id" {
  description = "Target GCP project ID for this ONEBE environment."
  type        = string
}

variable "environment" {
  description = "Deployment environment name (staging or production)."
  type        = string

  validation {
    condition     = contains(["staging", "production"], var.environment)
    error_message = "environment must be either staging or production."
  }
}

variable "region" {
  description = "GCP region (ADR 0009 proposes us-central1 for L4 GPU & storage free tier)."
  type        = string
  default     = "us-central1"
}

variable "billing_account_id" {
  description = "Billing account ID used for alerts-only budget policy."
  type        = string
}

variable "monthly_budget_amount" {
  description = "Monthly budget alert ceiling in USD (ADR 0009)."
  type        = number
  default     = 250
}

variable "budget_alert_email" {
  description = "Notification email address for billing, uptime, 5xx, and GPU alerts."
  type        = string
  default     = ""
}

variable "github_repository" {
  description = "GitHub repository slug (owner/name) trusted via Workload Identity Federation."
  type        = string
  default     = "ManikumarPokala/ONEBE"
}

variable "web_origin" {
  description = "Public origin URL allowed for OIDC callbacks and CORS."
  type        = string
}

variable "api_image" {
  description = "Digest-pinned Artifact Registry container image for the API service."
  type        = string
}

variable "web_image" {
  description = "Digest-pinned Artifact Registry container image for the production Web SPA."
  type        = string
}

variable "media_image" {
  description = "Digest-pinned Artifact Registry container image for media rendering jobs."
  type        = string
}

variable "vllm_image" {
  description = "Container image URI for the self-hosted open-weight vLLM server (ADR 0005)."
  type        = string
  default     = "vllm/vllm-openai:v0.9.1"
}

variable "model_id" {
  description = "Open-weight model identifier served by vLLM (ADR 0006, MODEL_EVALUATION.md)."
  type        = string
  default     = "google/gemma-4-12B-it-qat-w4a16-ct"
}

variable "db_tier" {
  description = "Cloud SQL PostgreSQL machine tier (db-f1-micro staging, db-g1-small prod)."
  type        = string
  default     = "db-f1-micro"
}

variable "db_disk_size_gb" {
  description = "Initial Cloud SQL SSD storage size in GiB."
  type        = number
  default     = 10
}

variable "deletion_protection" {
  description = "Protect Cloud SQL instance from accidental Terraform deletion (true in prod)."
  type        = bool
  default     = false
}

variable "enable_cloud_scheduler_db_stop" {
  description = "Schedule off-hours stop/start for staging Cloud SQL (ADR 0009)."
  type        = bool
  default     = false
}

variable "db_schedule_timezone" {
  description = "IANA timezone for staging Cloud SQL off-hours schedule."
  type        = string
  default     = "Asia/Kolkata"
}

variable "artifact_keep_versions" {
  description = "Number of recent tagged container image versions retained in Artifact Registry."
  type        = number
  default     = 5
}
