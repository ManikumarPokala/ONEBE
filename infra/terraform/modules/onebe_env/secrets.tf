locals {
  secret_names = {
    session_secret       = "${local.prefix}-session-secret"
    google_client_id     = "${local.prefix}-google-client-id"
    google_client_secret = "${local.prefix}-google-client-secret"
    database_url         = "${local.prefix}-database-url"
    db_password          = "${local.prefix}-db-password"
  }
}

# Empty Secret Manager containers; actual secret versions are supplied out-of-band after Hard Stop 2.
resource "google_secret_manager_secret" "app" {
  for_each = local.secret_names

  project   = var.project_id
  secret_id = each.value

  replication {
    auto {}
  }

  depends_on = [google_project_service.enabled]
}
