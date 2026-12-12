locals {
  secret_names = {
    session_secret       = "${local.prefix}-session-secret"
    google_client_id     = "${local.prefix}-google-client-id"
    google_client_secret = "${local.prefix}-google-client-secret"
    database_url         = "${local.prefix}-database-url"
    db_password          = "${local.prefix}-db-password"
  }
}

resource "google_secret_manager_secret" "app" {
  for_each = local.secret_names

  project   = var.project_id
  secret_id = each.value

  replication {
    auto {}
  }

  depends_on = [google_project_service.enabled]
}

resource "random_password" "session_secret" {
  length  = 48
  special = false
}

resource "google_secret_manager_secret_version" "session_secret" {
  secret      = google_secret_manager_secret.app["session_secret"].id
  secret_data = random_password.session_secret.result
}

# Placeholder OAuth secret versions ensure `version = "latest"` resolves during initial apply;
# operators replace these versions out-of-band via `gcloud secrets versions add` without drift.
resource "google_secret_manager_secret_version" "google_client_id_placeholder" {
  secret      = google_secret_manager_secret.app["google_client_id"].id
  secret_data = "replace-with-google-oauth-client-id"

  lifecycle {
    ignore_changes = [secret_data]
  }
}

resource "google_secret_manager_secret_version" "google_client_secret_placeholder" {
  secret      = google_secret_manager_secret.app["google_client_secret"].id
  secret_data = "replace-with-google-oauth-client-secret"

  lifecycle {
    ignore_changes = [secret_data]
  }
}
