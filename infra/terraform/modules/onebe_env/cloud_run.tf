resource "google_cloud_run_v2_service" "vllm" {
  provider            = google-beta
  project             = var.project_id
  name                = "${local.prefix}-vllm"
  location            = var.region
  ingress             = "INGRESS_TRAFFIC_INTERNAL_ONLY"
  deletion_protection = false

  template {
    service_account               = google_service_account.vllm.email
    timeout                       = "900s"
    gpu_zonal_redundancy_disabled = true

    scaling {
      min_instance_count = 0
      max_instance_count = 1
    }

    node_selector {
      accelerator = "nvidia-l4"
    }

    volumes {
      name = "model-weights"
      gcs {
        bucket    = google_storage_bucket.weights.name
        read_only = true
      }
    }

    containers {
      image = var.vllm_image
      args = [
        "--model", "/models/${var.model_id}",
        "--served-model-name", var.model_id,
        "--max-model-len", "16384",
        "--port", "8080",
      ]

      ports {
        container_port = 8080
      }

      env {
        name  = "HF_HUB_OFFLINE"
        value = "1"
      }
      env {
        name  = "TRANSFORMERS_OFFLINE"
        value = "1"
      }

      resources {
        limits = {
          cpu              = "4"
          memory           = "16Gi"
          "nvidia.com/gpu" = "1"
        }
        cpu_idle          = false
        startup_cpu_boost = true
      }

      volume_mounts {
        name       = "model-weights"
        mount_path = "/models"
      }

      startup_probe {
        http_get {
          path = "/health"
          port = 8080
        }
        initial_delay_seconds = 120
        period_seconds        = 15
        timeout_seconds       = 5
        failure_threshold     = 12
      }
    }
  }

  depends_on = [google_project_service.enabled]
}

resource "google_cloud_run_v2_service" "api" {
  project             = var.project_id
  name                = "${local.prefix}-api"
  location            = var.region
  ingress             = "INGRESS_TRAFFIC_ALL"
  deletion_protection = false

  template {
    service_account = google_service_account.api.email
    timeout         = "600s"

    scaling {
      min_instance_count = 0
      max_instance_count = 4
    }

    vpc_access {
      egress = "ALL_TRAFFIC"
      network_interfaces {
        network    = google_compute_network.vpc.name
        subnetwork = google_compute_subnetwork.run_subnet.name
      }
    }

    volumes {
      name = "cloudsql"
      cloud_sql_instance {
        instances = [google_sql_database_instance.postgres.connection_name]
      }
    }

    containers {
      image = var.api_image

      ports {
        container_port = 8000
      }

      resources {
        limits = {
          cpu    = "2"
          memory = "2Gi"
        }
        cpu_idle = true
      }

      volume_mounts {
        name       = "cloudsql"
        mount_path = "/cloudsql"
      }

      env {
        name  = "ONEBE_ENV"
        value = var.environment
      }
      env {
        name  = "ONEBE_AUTH_MODE"
        value = "google"
      }
      env {
        name  = "ONEBE_LOG_FORMAT"
        value = "json"
      }
      env {
        name  = "ONEBE_WEB_ORIGIN"
        value = var.web_origin
      }
      env {
        name  = "ONEBE_GOOGLE_REDIRECT_URI"
        value = "${var.web_origin}/api/v1/auth/google/callback"
      }
      env {
        name  = "ONEBE_GCS_BUCKET"
        value = google_storage_bucket.media.name
      }
      env {
        name  = "ONEBE_GCS_ENDPOINT"
        value = "https://storage.googleapis.com"
      }
      env {
        name  = "ONEBE_MODEL_API_STYLE"
        value = "openai"
      }
      env {
        name  = "ONEBE_MODEL_BASE_URL"
        value = google_cloud_run_v2_service.vllm.uri
      }
      env {
        name  = "ONEBE_MODEL_ID"
        value = var.model_id
      }
      env {
        name  = "ONEBE_ENGINE_INLINE_EXECUTION"
        value = "false"
      }
      env {
        name  = "ONEBE_WORKER_JOB_NAME"
        value = "projects/${var.project_id}/locations/${var.region}/jobs/${local.prefix}-worker"
      }

      env {
        name = "ONEBE_SESSION_SECRET"
        value_source {
          secret_key_ref {
            secret  = google_secret_manager_secret.app["session_secret"].secret_id
            version = "latest"
          }
        }
      }
      env {
        name = "ONEBE_GOOGLE_CLIENT_ID"
        value_source {
          secret_key_ref {
            secret  = google_secret_manager_secret.app["google_client_id"].secret_id
            version = "latest"
          }
        }
      }
      env {
        name = "ONEBE_GOOGLE_CLIENT_SECRET"
        value_source {
          secret_key_ref {
            secret  = google_secret_manager_secret.app["google_client_secret"].secret_id
            version = "latest"
          }
        }
      }
      env {
        name = "ONEBE_DATABASE_URL"
        value_source {
          secret_key_ref {
            secret  = google_secret_manager_secret.app["database_url"].secret_id
            version = "latest"
          }
        }
      }

      startup_probe {
        http_get {
          path = "/health"
          port = 8000
        }
        period_seconds    = 10
        timeout_seconds   = 3
        failure_threshold = 6
      }

      liveness_probe {
        http_get {
          path = "/health"
          port = 8000
        }
        period_seconds  = 30
        timeout_seconds = 3
      }
    }
  }

  depends_on = [
    google_project_service.enabled,
    google_secret_manager_secret_iam_member.api_secrets,
    google_secret_manager_secret_version.session_secret,
    google_secret_manager_secret_version.google_client_id_placeholder,
    google_secret_manager_secret_version.google_client_secret_placeholder,
    google_secret_manager_secret_version.database_url,
  ]
}

resource "google_cloud_run_v2_service" "web" {
  project             = var.project_id
  name                = "${local.prefix}-web"
  location            = var.region
  ingress             = "INGRESS_TRAFFIC_ALL"
  deletion_protection = false

  template {
    scaling {
      min_instance_count = 0
      max_instance_count = 4
    }

    containers {
      image = var.web_image

      ports {
        container_port = 8080
      }

      env {
        name  = "API_UPSTREAM_SCHEME"
        value = "https"
      }
      env {
        name  = "API_UPSTREAM_HOST"
        value = replace(google_cloud_run_v2_service.api.uri, "https://", "")
      }

      resources {
        limits = {
          cpu    = "1"
          memory = "512Mi"
        }
        cpu_idle = true
      }

      startup_probe {
        http_get {
          path = "/health"
          port = 8080
        }
        period_seconds  = 10
        timeout_seconds = 3
      }
    }
  }

  depends_on = [google_project_service.enabled]
}

resource "google_cloud_run_v2_job" "migrate" {
  project             = var.project_id
  name                = "${local.prefix}-migrate"
  location            = var.region
  deletion_protection = false

  template {
    template {
      service_account = google_service_account.worker.email
      max_retries     = 0
      timeout         = "600s"

      volumes {
        name = "cloudsql"
        cloud_sql_instance {
          instances = [google_sql_database_instance.postgres.connection_name]
        }
      }

      containers {
        image   = var.api_image
        command = ["python", "-m", "onebe_api.cli", "migrate"]

        resources {
          limits = {
            cpu    = "1"
            memory = "1Gi"
          }
        }

        volume_mounts {
          name       = "cloudsql"
          mount_path = "/cloudsql"
        }

        env {
          name  = "ONEBE_ENV"
          value = var.environment
        }
        env {
          name = "ONEBE_DATABASE_URL"
          value_source {
            secret_key_ref {
              secret  = google_secret_manager_secret.app["database_url"].secret_id
              version = "latest"
            }
          }
        }
      }
    }
  }

  depends_on = [
    google_project_service.enabled,
    google_secret_manager_secret_iam_member.worker_database_url,
    google_secret_manager_secret_version.database_url,
  ]
}

resource "google_cloud_run_v2_job" "worker" {
  project             = var.project_id
  name                = "${local.prefix}-worker"
  location            = var.region
  deletion_protection = false

  template {
    template {
      service_account = google_service_account.worker.email
      max_retries     = 1
      timeout         = "3600s"

      vpc_access {
        egress = "ALL_TRAFFIC"
        network_interfaces {
          network    = google_compute_network.vpc.name
          subnetwork = google_compute_subnetwork.run_subnet.name
        }
      }

      volumes {
        name = "cloudsql"
        cloud_sql_instance {
          instances = [google_sql_database_instance.postgres.connection_name]
        }
      }

      containers {
        image   = var.api_image
        command = ["python", "-m", "onebe_api.cli", "worker", "--drain"]

        resources {
          limits = {
            cpu    = "1"
            memory = "2Gi"
          }
        }

        volume_mounts {
          name       = "cloudsql"
          mount_path = "/cloudsql"
        }

        env {
          name  = "ONEBE_ENV"
          value = var.environment
        }
        env {
          name  = "ONEBE_LOG_FORMAT"
          value = "json"
        }
        env {
          name  = "ONEBE_GCS_BUCKET"
          value = google_storage_bucket.media.name
        }
        env {
          name  = "ONEBE_MODEL_API_STYLE"
          value = "openai"
        }
        env {
          name  = "ONEBE_MODEL_BASE_URL"
          value = google_cloud_run_v2_service.vllm.uri
        }
        env {
          name  = "ONEBE_MODEL_ID"
          value = var.model_id
        }
        env {
          name = "ONEBE_DATABASE_URL"
          value_source {
            secret_key_ref {
              secret  = google_secret_manager_secret.app["database_url"].secret_id
              version = "latest"
            }
          }
        }
      }
    }
  }

  depends_on = [
    google_project_service.enabled,
    google_secret_manager_secret_iam_member.worker_database_url,
    google_secret_manager_secret_version.database_url,
  ]
}

resource "google_cloud_run_v2_job" "media_job" {
  project             = var.project_id
  name                = "${local.prefix}-media-job"
  location            = var.region
  deletion_protection = false

  template {
    template {
      service_account = google_service_account.media.email
      max_retries     = 1
      timeout         = "1800s"

      containers {
        image = var.media_image

        resources {
          limits = {
            cpu    = "4"
            memory = "8Gi"
          }
        }

        env {
          name  = "ONEBE_ENV"
          value = var.environment
        }
        env {
          name  = "ONEBE_GCS_BUCKET"
          value = google_storage_bucket.media.name
        }
      }
    }
  }

  depends_on = [google_project_service.enabled]
}
