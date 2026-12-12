resource "google_monitoring_notification_channel" "email" {
  count        = var.budget_alert_email != "" ? 1 : 0
  project      = var.project_id
  display_name = "ONEBE ${var.environment} Ops Email"
  type         = "email"

  labels = {
    email_address = var.budget_alert_email
  }

  depends_on = [google_project_service.enabled]
}

locals {
  notification_channels = [for ch in google_monitoring_notification_channel.email : ch.id]
  api_host              = replace(google_cloud_run_v2_service.api.uri, "https://", "")
  web_host              = replace(google_cloud_run_v2_service.web.uri, "https://", "")
}

resource "google_monitoring_uptime_check_config" "api_health" {
  project      = var.project_id
  display_name = "${local.prefix}-api-health"
  timeout      = "10s"
  period       = "300s"

  http_check {
    path         = "/health"
    port         = 443
    use_ssl      = true
    validate_ssl = true
  }

  monitored_resource {
    type = "uptime_url"
    labels = {
      project_id = var.project_id
      host       = local.api_host
    }
  }

  depends_on = [google_project_service.enabled]
}

resource "google_monitoring_uptime_check_config" "web_health" {
  project      = var.project_id
  display_name = "${local.prefix}-web-health"
  timeout      = "10s"
  period       = "300s"

  http_check {
    path         = "/health"
    port         = 443
    use_ssl      = true
    validate_ssl = true
  }

  monitored_resource {
    type = "uptime_url"
    labels = {
      project_id = var.project_id
      host       = local.web_host
    }
  }

  depends_on = [google_project_service.enabled]
}

resource "google_monitoring_alert_policy" "api_5xx_errors" {
  project      = var.project_id
  display_name = "${local.prefix} API HTTP 5xx Error Rate"
  combiner     = "OR"

  conditions {
    display_name = "Cloud Run API 5xx responses > 5 per minute"
    condition_threshold {
      filter          = "resource.type = \"cloud_run_revision\" AND resource.labels.service_name = \"${google_cloud_run_v2_service.api.name}\" AND metric.type = \"run.googleapis.com/request_count\" AND metric.labels.response_code_class = \"5xx\""
      duration        = "60s"
      comparison      = "COMPARISON_GT"
      threshold_value = 5
      aggregations {
        alignment_period   = "60s"
        per_series_aligner = "ALIGN_SUM"
      }
    }
  }

  notification_channels = local.notification_channels
  depends_on            = [google_project_service.enabled]
}

resource "google_monitoring_alert_policy" "gpu_sustained_active" {
  project      = var.project_id
  display_name = "${local.prefix} vLLM GPU Sustained Active Alert"
  combiner     = "OR"

  conditions {
    display_name = "vLLM billable container instance time > 40m per hour"
    condition_threshold {
      filter          = "resource.type = \"cloud_run_revision\" AND resource.labels.service_name = \"${google_cloud_run_v2_service.vllm.name}\" AND metric.type = \"run.googleapis.com/container/billable_instance_time\""
      duration        = "300s"
      comparison      = "COMPARISON_GT"
      threshold_value = 2400
      aggregations {
        alignment_period   = "3600s"
        per_series_aligner = "ALIGN_SUM"
      }
    }
  }

  notification_channels = local.notification_channels
  depends_on            = [google_project_service.enabled]
}

# Alerts-only monthly budget (ADR 0009): 50% / 90% / 100% actual and 100% forecast.
resource "google_billing_budget" "monthly_guard" {
  billing_account = var.billing_account_id
  display_name    = "${local.prefix}-monthly-budget"

  budget_filter {
    projects = ["projects/${data.google_project.current.number}"]
  }

  amount {
    specified_amount {
      currency_code = "USD"
      units         = tostring(var.monthly_budget_amount)
    }
  }

  threshold_rules {
    threshold_percent = 0.5
    spend_basis       = "CURRENT_SPEND"
  }

  threshold_rules {
    threshold_percent = 0.9
    spend_basis       = "CURRENT_SPEND"
  }

  threshold_rules {
    threshold_percent = 1.0
    spend_basis       = "CURRENT_SPEND"
  }

  threshold_rules {
    threshold_percent = 1.0
    spend_basis       = "FORECASTED_SPEND"
  }

  all_updates_rule {
    monitoring_notification_channels = local.notification_channels
    disable_default_iam_recipients   = false
  }

  depends_on = [google_project_service.enabled]
}
