terraform {
  required_version = ">= 1.8.0"

  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "~> 6.0"
    }
    google-beta = {
      source  = "hashicorp/google-beta"
      version = "~> 6.0"
    }
  }
}

provider "google" {
  project = var.project_id
  region  = var.region
}

provider "google-beta" {
  project = var.project_id
  region  = var.region
}

module "onebe_production" {
  source = "../../modules/onebe_env"

  project_id                     = var.project_id
  environment                    = "production"
  region                         = var.region
  billing_account_id             = var.billing_account_id
  monthly_budget_amount          = 250
  budget_alert_email             = var.budget_alert_email
  github_repository              = var.github_repository
  web_origin                     = var.web_origin
  api_image                      = var.api_image
  web_image                      = var.web_image
  media_image                    = var.media_image
  vllm_image                     = var.vllm_image
  model_id                       = var.model_id
  db_tier                        = "db-g1-small"
  db_disk_size_gb                = 20
  deletion_protection            = true
  enable_cloud_scheduler_db_stop = false
}
