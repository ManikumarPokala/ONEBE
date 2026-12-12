resource "google_service_account" "api" {
  project      = var.project_id
  account_id   = "${local.prefix}-api"
  display_name = "ONEBE ${var.environment} API Service"
}

resource "google_service_account" "worker" {
  project      = var.project_id
  account_id   = "${local.prefix}-worker"
  display_name = "ONEBE ${var.environment} Workflow Worker"
}

resource "google_service_account" "media" {
  project      = var.project_id
  account_id   = "${local.prefix}-media"
  display_name = "ONEBE ${var.environment} Media Renderer"
}

resource "google_service_account" "vllm" {
  project      = var.project_id
  account_id   = "${local.prefix}-vllm"
  display_name = "ONEBE ${var.environment} vLLM GPU Server"
}

resource "google_service_account" "deployer" {
  project      = var.project_id
  account_id   = "${local.prefix}-deployer"
  display_name = "ONEBE ${var.environment} GitHub CI/CD Deployer"
}

resource "google_service_account" "scheduler" {
  count        = var.enable_cloud_scheduler_db_stop ? 1 : 0
  project      = var.project_id
  account_id   = "${local.prefix}-sql-sched"
  display_name = "ONEBE ${var.environment} Cloud SQL Scheduler"
}

# Storage bucket least-privilege bindings
resource "google_storage_bucket_iam_member" "api_media" {
  bucket = google_storage_bucket.media.name
  role   = "roles/storage.objectAdmin"
  member = "serviceAccount:${google_service_account.api.email}"
}

resource "google_storage_bucket_iam_member" "worker_media" {
  bucket = google_storage_bucket.media.name
  role   = "roles/storage.objectAdmin"
  member = "serviceAccount:${google_service_account.worker.email}"
}

resource "google_storage_bucket_iam_member" "media_bucket" {
  bucket = google_storage_bucket.media.name
  role   = "roles/storage.objectAdmin"
  member = "serviceAccount:${google_service_account.media.email}"
}

resource "google_storage_bucket_iam_member" "vllm_weights_viewer" {
  bucket = google_storage_bucket.weights.name
  role   = "roles/storage.objectViewer"
  member = "serviceAccount:${google_service_account.vllm.email}"
}

# Cloud SQL & Logging permissions
resource "google_project_iam_member" "runtime_sql_clients" {
  for_each = toset([
    google_service_account.api.email,
    google_service_account.worker.email,
  ])
  project = var.project_id
  role    = "roles/cloudsql.client"
  member  = "serviceAccount:${each.value}"
}

resource "google_project_iam_member" "runtime_log_writers" {
  for_each = toset([
    google_service_account.api.email,
    google_service_account.worker.email,
    google_service_account.media.email,
    google_service_account.vllm.email,
  ])
  project = var.project_id
  role    = "roles/logging.logWriter"
  member  = "serviceAccount:${each.value}"
}

# Scoped Secret Manager access
resource "google_secret_manager_secret_iam_member" "api_secrets" {
  for_each = toset([
    "session_secret",
    "google_client_id",
    "google_client_secret",
    "database_url",
  ])
  project   = var.project_id
  secret_id = google_secret_manager_secret.app[each.value].secret_id
  role      = "roles/secretmanager.secretAccessor"
  member    = "serviceAccount:${google_service_account.api.email}"
}

resource "google_secret_manager_secret_iam_member" "worker_database_url" {
  project   = var.project_id
  secret_id = google_secret_manager_secret.app["database_url"].secret_id
  role      = "roles/secretmanager.secretAccessor"
  member    = "serviceAccount:${google_service_account.worker.email}"
}

# Only API and Worker service accounts may invoke internal vLLM Cloud Run service.
resource "google_cloud_run_v2_service_iam_member" "vllm_invokers" {
  for_each = toset([
    google_service_account.api.email,
    google_service_account.worker.email,
  ])
  project  = var.project_id
  location = var.region
  name     = google_cloud_run_v2_service.vllm.name
  role     = "roles/run.invoker"
  member   = "serviceAccount:${each.value}"
}

# App-level Google OIDC + CSRF (ADR 0008 Option A) guards user endpoints; public Cloud Run invocation
# allows browser SPA traffic, OIDC callbacks, smoke checks, and Cloud Monitoring uptime checks.
resource "google_cloud_run_v2_service_iam_member" "web_public_invoker" {
  project  = var.project_id
  location = var.region
  name     = google_cloud_run_v2_service.web.name
  role     = "roles/run.invoker"
  member   = "allUsers"
}

resource "google_cloud_run_v2_service_iam_member" "api_public_invoker" {
  project  = var.project_id
  location = var.region
  name     = google_cloud_run_v2_service.api.name
  role     = "roles/run.invoker"
  member   = "allUsers"
}

resource "google_cloud_run_v2_job_iam_member" "api_runs_worker" {
  project  = var.project_id
  location = var.region
  name     = google_cloud_run_v2_job.worker.name
  role     = "roles/run.invoker"
  member   = "serviceAccount:${google_service_account.api.email}"
}

# Workload Identity Federation (OIDC, zero long-lived JSON keys) for GitHub Actions CI/CD
resource "google_iam_workload_identity_pool" "github" {
  project                   = var.project_id
  workload_identity_pool_id = "${local.prefix}-github-pool"
  display_name              = "GitHub Actions Pool (${var.environment})"
  depends_on                = [google_project_service.enabled]
}

resource "google_iam_workload_identity_pool_provider" "github" {
  project                            = var.project_id
  workload_identity_pool_id          = google_iam_workload_identity_pool.github.workload_identity_pool_id
  workload_identity_pool_provider_id = "github-oidc"
  display_name                       = "GitHub OIDC Provider"

  attribute_mapping = {
    "google.subject"       = "assertion.sub"
    "attribute.actor"      = "assertion.actor"
    "attribute.repository" = "assertion.repository"
    "attribute.ref"        = "assertion.ref"
    "attribute.env"        = "assertion.environment"
  }

  attribute_condition = "assertion.repository == '${var.github_repository}' && assertion.environment == '${var.environment}'"

  oidc {
    issuer_uri = "https://token.actions.githubusercontent.com"
  }
}

resource "google_service_account_iam_member" "deployer_wif" {
  service_account_id = google_service_account.deployer.name
  role               = "roles/iam.workloadIdentityUser"
  member             = "principalSet://iam.googleapis.com/${google_iam_workload_identity_pool.github.name}/attribute.env/${var.environment}"
}

resource "google_project_iam_member" "deployer_roles" {
  for_each = toset([
    "roles/artifactregistry.writer",
    "roles/run.developer",
    "roles/cloudsql.admin",
    "roles/iam.serviceAccountUser",
  ])
  project = var.project_id
  role    = each.value
  member  = "serviceAccount:${google_service_account.deployer.email}"
}

resource "google_project_iam_member" "scheduler_sql_admin" {
  count   = var.enable_cloud_scheduler_db_stop ? 1 : 0
  project = var.project_id
  role    = "roles/cloudsql.editor"
  member  = "serviceAccount:${google_service_account.scheduler[0].email}"
}
