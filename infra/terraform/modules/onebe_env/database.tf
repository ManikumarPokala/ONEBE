resource "random_password" "db_app" {
  length  = 32
  special = false
}

resource "google_secret_manager_secret_version" "db_password" {
  secret      = google_secret_manager_secret.app["db_password"].id
  secret_data = random_password.db_app.result
}

resource "google_secret_manager_secret_version" "database_url" {
  secret      = google_secret_manager_secret.app["database_url"].id
  secret_data = "postgresql+psycopg://onebe_app:${random_password.db_app.result}@/onebe?host=/cloudsql/${google_sql_database_instance.postgres.connection_name}"
  depends_on  = [google_sql_user.onebe_app]
}

resource "google_sql_database_instance" "postgres" {
  project             = var.project_id
  name                = "${local.prefix}-pg16"
  region              = var.region
  database_version    = "POSTGRES_16"
  deletion_protection = var.deletion_protection

  settings {
    tier              = var.db_tier
    availability_type = "ZONAL"
    disk_type         = "PD_SSD"
    disk_size         = var.db_disk_size_gb
    disk_autoresize   = true

    backup_configuration {
      enabled                        = true
      start_time                     = "02:00"
      point_in_time_recovery_enabled = true
      transaction_log_retention_days = 7
      backup_retention_settings {
        retained_backups = 7
        retention_unit   = "COUNT"
      }
    }

    ip_configuration {
      ipv4_enabled = true
    }

    database_flags {
      name  = "max_connections"
      value = "50"
    }
  }

  depends_on = [google_project_service.enabled]
}

resource "google_sql_database" "onebe" {
  project  = var.project_id
  name     = "onebe"
  instance = google_sql_database_instance.postgres.name
}

resource "google_sql_user" "onebe_app" {
  project  = var.project_id
  name     = "onebe_app"
  instance = google_sql_database_instance.postgres.name
  password = random_password.db_app.result
}

# Staging cost optimization: stop shared-core DB outside working hours (ADR 0009).
resource "google_cloud_scheduler_job" "stop_staging_db" {
  count       = var.enable_cloud_scheduler_db_stop ? 1 : 0
  project     = var.project_id
  region      = var.region
  name        = "${local.prefix}-stop-db"
  description = "Stop staging Cloud SQL outside working hours to minimize cost (ADR 0009)."
  schedule    = "0 22 * * *"
  time_zone   = var.db_schedule_timezone

  http_target {
    http_method = "PATCH"
    uri         = "https://sqladmin.googleapis.com/v1/projects/${var.project_id}/instances/${google_sql_database_instance.postgres.name}"
    headers = {
      "Content-Type" = "application/json"
    }
    body = base64encode(jsonencode({
      settings = {
        activationPolicy = "NEVER"
      }
    }))
    oauth_token {
      service_account_email = google_service_account.scheduler[0].email
    }
  }

  depends_on = [google_project_service.enabled]
}

resource "google_cloud_scheduler_job" "start_staging_db" {
  count       = var.enable_cloud_scheduler_db_stop ? 1 : 0
  project     = var.project_id
  region      = var.region
  name        = "${local.prefix}-start-db"
  description = "Start staging Cloud SQL on weekday mornings (ADR 0009)."
  schedule    = "0 8 * * 1-6"
  time_zone   = var.db_schedule_timezone

  http_target {
    http_method = "PATCH"
    uri         = "https://sqladmin.googleapis.com/v1/projects/${var.project_id}/instances/${google_sql_database_instance.postgres.name}"
    headers = {
      "Content-Type" = "application/json"
    }
    body = base64encode(jsonencode({
      settings = {
        activationPolicy = "ALWAYS"
      }
    }))
    oauth_token {
      service_account_email = google_service_account.scheduler[0].email
    }
  }

  depends_on = [google_project_service.enabled]
}
